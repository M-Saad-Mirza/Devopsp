# Devopsp

## Run the full HandoverAI application

The trained 1,000-update LoRA adapter is now the default chatbot in the original application. See [Codespaces and Windows setup](handover-ai/docs/TRAINED_MODEL.md).

## Standalone trained model tester

The Colab-trained adapter and its scores are in [fine_tuning/trained](fine_tuning/trained).
On Windows with Python 3.12, double-click **Run_HandoverAI.bat**. In Codespaces, run the command below from the repository root and open port 7860 in the Ports panel.

```bash
bash fine_tuning/trained/run.sh
```

This standalone model tester works with pasted project notes. The full application above uses its own database and authorized retrieval with this same adapter.
