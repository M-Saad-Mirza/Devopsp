"""Continue HandoverAI LoRA training from the saved adapter, keeping v1 intact."""
import json, os, random, math
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

root = Path(__file__).resolve().parent
previous = root.parent / "fine_tuning"
base_id = "Qwen/Qwen2.5-0.5B-Instruct"
source = os.environ.get("BASE_MODEL", base_id)
torch.set_num_threads(4)
torch.manual_seed(42)
tok = AutoTokenizer.from_pretrained(source)
base = AutoModelForCausalLM.from_pretrained(source, torch_dtype=torch.float32)
base.config.use_cache = False
model = PeftModel.from_pretrained(base, previous / "models/handover/adapter", is_trainable=True)
model.peft_config["default"].base_model_name_or_path = base_id
model.print_trainable_parameters()

def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]

def encode(row):
    turns = [{"role":"system","content":"Answer using the provided context."},
             {"role":"user","content":"Context: "+row["input"]+"\nQuestion: "+row["instruction"]}]
    prompt = tok.apply_chat_template(turns, tokenize=True, add_generation_prompt=True)
    answer = tok.encode(row["output"], add_special_tokens=False) + [tok.eos_token_id]
    assert len(prompt) + len(answer) <= 512
    return torch.tensor([prompt + answer[:-1]]), torch.tensor(answer)

train = read(root / "train.jsonl")
test = read(previous / "data/test.jsonl")
assert len(train) == 32 and len(test) == 20
for key in ("instruction","input"):
    assert not {x[key] for x in train} & {x[key] for x in test}
batches = [encode(row) for row in train]
held = [encode(row) for row in test]

def loss(pair):
    x, y = pair
    # Only predict answer tokens, including the final EOS.
    logits = model(input_ids=x, logits_to_keep=len(y)).logits[0]
    return torch.nn.functional.cross_entropy(logits, y)

@torch.no_grad()
def evaluate(data):
    model.eval()
    values = [loss(pair).item() for pair in data]
    assert all(math.isfinite(v) for v in values)
    return {"mean_answer_nll":sum(values)/len(values), "per_question":values}

metrics = {"base":base_id, "new":24, "replay":8, "held_out":len(test), "steps":[]}
metrics["before"] = evaluate(held)
print("Original test NLL", metrics["before"]["mean_answer_nll"])
params = [p for p in model.parameters() if p.requires_grad]
assert sum(p.numel() for p in params) == 540672
opt = torch.optim.AdamW(params, lr=5e-5, weight_decay=0.0)
random.Random(42).shuffle(batches)
model.train()
for i in range(0, len(batches), 4):
    opt.zero_grad(set_to_none=True)
    total = 0
    for sample in batches[i:i+4]:
        value = loss(sample) / 4
        value.backward()
        total += value.item()
    torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
    opt.step()
    metrics["steps"].append(total)
    print("Step", i//4+1, "/ 8, loss", total)
model.save_pretrained(root / "adapter", save_embedding_layers=False)
metrics["after"] = evaluate(held)
print("Continued test NLL", metrics["after"]["mean_answer_nll"])
(root / "metrics.json").write_text(json.dumps(metrics, indent=2)+"\n")
