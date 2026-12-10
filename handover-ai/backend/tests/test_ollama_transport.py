"""Exercise the real LlamaIndex/Ollama HTTP client against a local test server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from types import SimpleNamespace

import pytest

from app.services.ai import LocalAI


def test_ollama_transport_uses_messages_model_and_json_mode(tmp_path):
    pytest.importorskip("llama_index.llms.ollama")
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, payload))
            value = '{"items":[]}' if payload.get("format") == "json" else "Release is Friday. [1]"
            body = json.dumps({"model": "qwen2.5:3b", "message": {"role": "assistant", "content": value}, "done": True, "prompt_eval_count": 10, "eval_count": 5}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        settings = SimpleNamespace(data_dir=tmp_path, embedding_model="test", whisper_model="test", ollama_model="qwen2.5:3b", ollama_base_url=f"http://127.0.0.1:{server.server_port}")
        ai = LocalAI(settings)
        answer = ai._generate("Only use evidence", "When is release?", [{"role": "user", "content": "Earlier question"}])
        assert answer == "Release is Friday. [1]"
        assert ai.extract_items("No decisions or tasks.") == []
        assert all(path == "/api/chat" for path, _ in requests)
        assert all(payload["model"] == "qwen2.5:3b" and payload["stream"] is False for _, payload in requests)
        assert requests[0][1]["messages"][0]["role"] == "system"
        assert requests[0][1]["messages"][1]["content"] == "Earlier question"
        assert requests[1][1]["format"] == "json"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
