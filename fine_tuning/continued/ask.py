"""Run a single context-based question with the continued adapter."""
import os
import sys
from pathlib import Path
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

if len(sys.argv) != 3:
    raise SystemExit('Usage: python ask.py "context" "question"')
torch.set_num_threads(4)
source = os.environ.get("BASE_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
tokenizer = AutoTokenizer.from_pretrained(source)
base = AutoModelForCausalLM.from_pretrained(source, torch_dtype=torch.float32)
model = PeftModel.from_pretrained(base, Path(__file__).resolve().parent / "adapter").eval()
messages = [
    {"role": "system", "content": "Answer using the provided context."},
    {"role": "user", "content": f"Context: {sys.argv[1]}\nQuestion: {sys.argv[2]}"},
]
prompt = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, return_tensors="pt")
with torch.inference_mode():
    result = model.generate(input_ids=prompt, attention_mask=torch.ones_like(prompt),
                            max_new_tokens=64, do_sample=False, pad_token_id=tokenizer.pad_token_id)
print(tokenizer.decode(result[0, prompt.size(1):], skip_special_tokens=True))
