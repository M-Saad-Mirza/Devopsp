# Devopsp

## Run the trained HandoverAI model

The Colab-trained adapter and its scores are in [fine_tuning/trained](fine_tuning/trained).
On Windows with Python 3.12, double-click **Run_HandoverAI.bat**. In Codespaces, run the command below from the repository root and open port 7860 in the Ports panel.

```bash
bash fine_tuning/trained/run.sh
```

This standalone model tester works with pasted project notes. The full handover-ai application has its own database, retrieval and Ollama configuration.
