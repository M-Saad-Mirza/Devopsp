# HandoverAI trained model

This is the selected LoRA adapter from the Tesla T4 run (1,000 updates, two passes through 4,000 rows). The validation loss fell from 0.3857 to 0.3670. Held-out loss was 0.2317 on 500 examples. These are token losses, not accuracy percentages. See [results.json](results.json) for the run history. The three exported model and results files are stored unpacked so they work immediately.

## Launch

Use 64-bit Python 3.12. A CPU is sufficient. The first run installs packages and downloads about 1 GB for Qwen2.5-0.5B-Instruct. The model is cached for reuse. You can set BASE_MODEL to a local directory containing the same base weights and tokenizer.

- Windows: Extract the whole repository ZIP first. Double-click Run_HandoverAI.bat at the repository root. Keep the terminal open and visit http://127.0.0.1:7860/ if the browser does not open.
- GitHub Codespaces: From the repository root run `bash fine_tuning/trained/run.sh`. Open the Ports panel and choose Open in Browser for port 7860. If necessary, forward port 7860 manually and keep it private.
- Linux: Use the same command and open http://127.0.0.1:7860/ in the local browser.

Edit the project note, enter a question and click **Get answer**. Stop the server with Ctrl+C. If port 7860 is busy, run ask.py with --port 7861 using the installed environment.

## Terminal example

From the repository root in Codespaces or Linux, run the following after setup.

```bash
fine_tuning/trained/.venv/bin/python fine_tuning/trained/ask.py "Sara owns the deployment." "Who owns the deployment?"
```

The model answers from the supplied text. Keep the prompt within 512 tokens. Check answers against the passage. This launcher does not modify the existing app, perform document retrieval or require a database. The adapter needs the 0.5B base specified in adapter_config.json and cannot be applied directly to the 3B Ollama model.

Adapter SHA-256: 37f7273f458f1d22df1d8a720986e2d079e7087dde70efad71ce3d16f0d818f7
