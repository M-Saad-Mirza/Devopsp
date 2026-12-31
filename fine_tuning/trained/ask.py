"""Use the 1,000-update HandoverAI adapter from a terminal or local browser."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = Path(__file__).resolve().parent
ADAPTER = ROOT / "adapter"
SHA = "37f7273f458f1d22df1d8a720986e2d079e7087dde70efad71ce3d16f0d818f7"


def load():
    if hashlib.sha256((ADAPTER / "adapter_model.safetensors").read_bytes()).hexdigest() != SHA:
        raise SystemExit("Trained adapter checksum mismatch. Download a fresh copy from GitHub.")
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    source = os.environ.get("BASE_MODEL") or "Qwen/Qwen2.5-0.5B-Instruct"
    print("Loading Qwen and the HandoverAI adapter. First run downloads about 1 GB.", flush=True)
    tok = AutoTokenizer.from_pretrained(source)
    base = AutoModelForCausalLM.from_pretrained(source, torch_dtype=torch.float32)
    model = PeftModel.from_pretrained(base, str(ADAPTER)).eval()
    settings = GenerationConfig(max_new_tokens=96, do_sample=False,
                                eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)

    @torch.inference_mode()
    def answer(context, question):
        if not all(isinstance(x, str) and x.strip() for x in (context, question)):
            raise ValueError("Enter both a passage and a question.")
        messages = [
            {"role": "system", "content": "Answer using the provided context."},
            {"role": "user", "content": f"Context: {context.strip()}\nQuestion: {question.strip()}"},
        ]
        ids = tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                      return_tensors="pt")
        if ids.size(1) > 512:
            raise ValueError("Please shorten the passage or question. The prompt exceeds 512 tokens.")
        result = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                generation_config=settings)
        return tok.decode(result[0, ids.size(1):], skip_special_tokens=True).strip()
    return answer


def serve(answer, port):
    page = (ROOT / "index.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, data, mime="application/json"):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.reply(200, page, "text/html")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/ask" or self.headers.get_content_type() != "application/json":
                return self.send_error(400)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 32768:
                    raise ValueError("Please enter a shorter passage.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected a question and context.")
                result = answer(data.get("context"), data.get("question"))
                self.reply(200, {"answer": result})
            except ValueError as exc:
                self.reply(400, {"error": str(exc)})
            except RuntimeError:
                self.reply(500, {"error": "Generation failed. Check available memory and retry."})

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        url = f"http://127.0.0.1:{port}/"
        print(f"Ready at {url}  |  Ctrl+C to stop", flush=True)
        if not os.getenv("CODESPACES"):
            threading.Timer(0.7, webbrowser.open, args=(url,)).start()
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("text", nargs="*", help='Optional "passage" "question"')
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    if len(args.text) not in (0, 2):
        parser.error('Use no arguments for the browser or pass "context" "question".')
    answer = load()
    try:
        if args.text:
            print(answer(*args.text))
        else:
            serve(answer, args.port)
    except ValueError as error:
        raise SystemExit(str(error))
    except KeyboardInterrupt:
        pass
