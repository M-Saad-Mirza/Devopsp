
import os
import json
import torch

from pathlib import Path
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer,
    DataCollatorForSeq2Seq
)
from peft import LoraConfig, get_peft_model

print("Starting fine-tuning...", flush=True)

# 1. Configuration
BASE_DIR = Path(__file__).resolve().parent
MODEL = "Qwen/Qwen2.5-0.5B-Instruct"

SMOKE = os.getenv("SMOKE") == "1"

OUTPUT = BASE_DIR / "models" / (
    "smoke" if SMOKE else "handover"
)

MAX_LENGTH = 512

torch.set_num_threads(min(os.cpu_count() or 2, 4))

# 2. Load tokenizer
print("Loading tokenizer...", flush=True)

tokenizer = AutoTokenizer.from_pretrained(MODEL)

if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

# 3. Load model
print("Loading Qwen model...", flush=True)

model = AutoModelForCausalLM.from_pretrained(
    MODEL,
    torch_dtype=torch.float32,
    low_cpu_mem_usage=True
)

model.config.use_cache = False

# 4. Configure LoRA fine-tuning
config = LoraConfig(
    r=8,
    lora_alpha=16,
    target_modules=["q_proj", "v_proj"],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM"
)

model = get_peft_model(model, config)
model.print_trainable_parameters()

# 5. Load custom JSONL dataset
# Uses built-in JSON instead of datasets.load_dataset

print("Loading custom training data...", flush=True)

with open(
    BASE_DIR / "data" / "train.jsonl",
    "r",
    encoding="utf-8"
) as f:
    raw_dataset = [
        json.loads(line)
        for line in f
        if line.strip()
    ]

if not raw_dataset:
    raise ValueError("Training dataset is empty.")

print(f"Loaded {len(raw_dataset)} training examples")

# 6. Prepare training examples

def prepare(example):

    messages = [
        {
            "role": "system",
            "content": "Answer using the provided context."
        },
        {
            "role": "user",
            "content": (
                "Context: " + example["input"]
                + "\nQuestion: "
                + example["instruction"]
            )
        }
    ]

    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=True
    )

    answer = tokenizer(
        example["output"],
        add_special_tokens=False
    )["input_ids"]

    answer = answer + [tokenizer.eos_token_id]

    ids = prompt + answer

    if len(ids) > MAX_LENGTH:
        raise ValueError(
            "Training example exceeds 512 tokens: "
            + example["instruction"]
        )

    return {
        "input_ids": ids,
        "attention_mask": [1] * len(ids),
        "labels": [-100] * len(prompt) + answer
    }

dataset = [
    prepare(example)
    for example in raw_dataset
]

print("Dataset preparation completed.")

# 7. Training configuration

args = TrainingArguments(
    output_dir=str(OUTPUT),
    num_train_epochs=2,
    max_steps=2 if SMOKE else -1,
    per_device_train_batch_size=1,
    gradient_accumulation_steps=1 if SMOKE else 4,
    learning_rate=2e-4,
    logging_steps=1,
    save_strategy="no",
    use_cpu=True,
    dataloader_pin_memory=False,
    report_to="none",
    seed=42
)

# 8. Data collator

collator = DataCollatorForSeq2Seq(
    tokenizer=tokenizer,
    label_pad_token_id=-100
)

# 9. Initialize trainer

trainer = Trainer(
    model=model,
    args=args,
    train_dataset=dataset,
    data_collator=collator
)

# 10. Start actual fine-tuning

print("Training started...", flush=True)

trainer.train()

# 11. Save fine-tuned LoRA adapter

adapter_path = OUTPUT / "adapter"

model.save_pretrained(str(adapter_path))
tokenizer.save_pretrained(str(adapter_path))

print("Fine-tuning completed successfully!")
print(f"Model saved to: {adapter_path}")
