# HandoverAI continued LoRA adapter

This directory contains a separate continuation of the Qwen2.5-0.5B-Instruct adapter at `../fine_tuning/models/handover/adapter` in commit `bef9541fc064df9312f7e281df0e62b8d7547d0c`. Keep the weights paired with the 0.5B Instruct base. They cannot be applied directly to the application's 3B Ollama model. No application settings changed.

## Ask a question

From this directory in a Python 3.12 virtual environment, run the following commands. The first inference downloads the public base model unless you set BASE_MODEL to its local directory.

```bash
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python ask.py "The Atlas handover is scheduled for Friday. Nadia will lead the review." "Who will lead the Atlas review?"
```

Supply the relevant passage with each question. The script tests the model alone. It does not search the application database or enforce project access rules.

## Data sources

The original run completed 40 steps over 80 examples in two epochs. The new run uses one pass through 32 rows in train.jsonl. Rows 1–24 are also available separately in new.jsonl.

| Rows | Source |
| --- | --- |
| 1–4 | Four JSON records in the outer fine_tuning/train.py, preserved verbatim as data after checking against the app documentation |
| 5–9 | handover-ai/docs/REQUIREMENTS.md, employee upload and review workflows |
| 10–12 | handover-ai/docs/AI_DESIGN.md, meeting pipeline |
| 13 | Synthetic missing-owner example based on the meeting workflow |
| 14–18 | handover-ai/docs/AI_DESIGN.md, retrieval, citations and handover summaries |
| 19–20 | SRS1 courseware requirements, multiple uploads and audio portfolios |
| 21 | SRS2 rail radio requirements, fallback indication |
| 22 | SRS3 enterprise project management, integrations |
| 23 | SRS4 integrated library system, development approach |
| 24 | SRS5 laboratory information system, online help |
| 25–32 | Eight examples sampled from ../fine_tuning/data/train.jsonl with Python random.Random(42).sample |

The SRS documents are in ../pdfs. The additional questions are curated examples, not an exhaustive conversion of the PDFs. The 20 existing test questions and their contexts were excluded from training.

## Reproduce

Run `python continue_train.py` in a fresh copy of this directory to regenerate adapter/ and metrics.json. The script always starts from the original adapter. The original trainer did not save optimizer state. This run starts a fresh AdamW optimizer at 0.00005 with gradient accumulation over four examples and eight updates. It retains the original chat template, EOS target, answer-only objective and 512-token limit. The seed is 42.

Base model weights SHA-256: `fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe`

Original adapter SHA-256: `79f5e1b351642d9e44549a1c2ecdc78f6e37476233e14b1b930ec873342236f4`

## Results

| Model | Mean answer negative log-likelihood on 20 held-out examples |
| --- | ---: |
| Original | 0.924367 |
| Continued | 0.914609 |

Each score averages the token loss within each reference answer, then averages across questions. Lower is better. Loss fell on 13 questions and rose on seven. The 1.06% relative reduction is a small improvement on this set. This test does not measure factual accuracy, application retrieval quality, or generalization to other documents.

All 96 LoRA tensors changed and all 540,672 values were finite. The saved adapter was reloaded in a separate process and answered the Atlas example above with “Nadia.”

Continued adapter SHA-256: `f595e0325bcc5a132e9ad451f5048654a5f3b52ee97f8b0d5b0ac316311d280f`
