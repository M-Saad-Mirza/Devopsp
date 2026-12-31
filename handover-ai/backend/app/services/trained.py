"""Local inference for the checked-in, 1,000-update HandoverAI LoRA adapter."""
from pathlib import Path
from hashlib import sha256
import os
import re

BASE_ID = "Qwen/Qwen2.5-0.5B-Instruct"
ADAPTER_SHA = "37f7273f458f1d22df1d8a720986e2d079e7087dde70efad71ce3d16f0d818f7"
CONTEXT_LIMIT = 512
NEW_TOKENS = 96


def paths(settings):
    base = settings.trained_base_dir or Path(settings.data_dir) / "models" / "qwen2.5-0.5b-instruct"
    return Path(base), Path(settings.trained_adapter_dir)


def ready(settings):
    base, adapter = paths(settings)
    return all((base / name).is_file() for name in ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json")) and all(
        (adapter / name).is_file() for name in ("adapter_config.json", "adapter_model.safetensors")
    )


def supported(answer, excerpt):
    # Require a contiguous textual span, preserving numbers, units and punctuation.
    def normalize(value):
        return " ".join(value.casefold().split())
    a, e = normalize(answer), normalize(excerpt)
    if not a or a.rstrip(".!") in {"no answer", "not enough information", "unanswerable", "unknown", "not provided", "cannot answer", "not available"}:
        return False
    if re.search(r"\[\d+\]", answer):
        return False
    a = a.rstrip(".")
    if not a:
        return False
    return re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", e) is not None


class TrainedModel:
    def __init__(self, settings):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel
        base, adapter = paths(settings)
        if not ready(settings):
            raise RuntimeError("Local base model or adapter is missing.")
        if sha256((adapter / "adapter_model.safetensors").read_bytes()).hexdigest() != ADAPTER_SHA:
            raise RuntimeError("Trained adapter checksum mismatch.")
        torch.set_num_threads(min(4, os.cpu_count() or 1))
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(str(base), local_files_only=True, trust_remote_code=False)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        model = AutoModelForCausalLM.from_pretrained(str(base), local_files_only=True, trust_remote_code=False,
                                                   dtype=torch.float16 if self.device == "cuda" else torch.float32)
        self.model = PeftModel.from_pretrained(model, str(adapter), local_files_only=True).to(self.device).eval()

    def prompt(self, context, question):
        return self.tokenizer.apply_chat_template([
            {"role": "system", "content": "Answer using the provided context."},
            {"role": "user", "content": f"Context: {context}\nQuestion: {question}"},
        ], tokenize=True, add_generation_prompt=True)

    def windows(self, excerpt, question):
        """Split passage tokens with overlap; reserve output and never truncate a question."""
        from app.services.ai import AIError
        budget = CONTEXT_LIMIT - NEW_TOKENS - len(self.prompt("", question)) - 8
        if budget < 32:
            raise AIError("Your question is too long for the trained model. Please shorten it and retry.")
        tokens = self.tokenizer.encode(excerpt, add_special_tokens=False)
        offset = 0
        while offset < len(tokens):
            end = min(offset + budget, len(tokens))
            while end > offset:
                context = self.tokenizer.decode(tokens[offset:end], skip_special_tokens=False)
                ids = self.prompt(context, question)
                if len(ids) + NEW_TOKENS <= CONTEXT_LIMIT:
                    break
                end -= 1
            if end == offset:
                raise AIError("The passage could not fit the trained model's context window.")
            yield context, ids
            if end == len(tokens):
                break
            offset = max(offset+1, end-min(32, (end-offset)//4))

    def answer(self, question, citations):
        from app.services.ai import AIError
        # Bound work on pathological passages (e.g. long unbroken text). No silent truncation.
        windows = []
        for citation in citations:
            for context, ids in self.windows(citation["excerpt"], question):
                windows.append((citation, context, ids))
                if len(windows) > 48:
                    raise AIError("Too much retrieved text for the trained model. Please ask a more specific question.")
        for citation, context, ids in windows:
            inputs = self.torch.tensor([ids], device=self.device)
            with self.torch.inference_mode():
                output = self.model.generate(input_ids=inputs, attention_mask=self.torch.ones_like(inputs),
                    max_new_tokens=NEW_TOKENS, do_sample=False, pad_token_id=self.tokenizer.pad_token_id)
            answer = self.tokenizer.decode(output[0, len(ids):], skip_special_tokens=True).strip()
            if supported(answer, context) and supported(answer, citation["excerpt"]):
                return answer, citation
        return None
