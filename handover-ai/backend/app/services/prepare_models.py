"""Explicit first-time downloads. Runtime AI uses these files locally only."""
from __future__ import annotations

import argparse
import json
import sys

from app.config import get_settings
from app.services.ai import _model_directory


def main():
    parser = argparse.ArgumentParser(description="Download Handover AI's local model weights.")
    parser.add_argument("--embeddings", action="store_true", help="Download the configured embedding model")
    parser.add_argument("--whisper", action="store_true", help="Download the configured speech model")
    options = parser.parse_args()
    if not options.embeddings and not options.whisper:
        parser.error("Choose --embeddings, --whisper, or both.")
    settings = get_settings()
    from pathlib import Path
    root = Path(settings.data_dir)
    try:
        if options.embeddings:
            from sentence_transformers import SentenceTransformer
            directory = _model_directory(root, "embedding", settings.embedding_model)
            print(f"Downloading embedding model: {settings.embedding_model}", flush=True)
            model = SentenceTransformer(settings.embedding_model, device="cpu", trust_remote_code=False)
            directory.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(str(directory))
            (directory / "handover_model.json").write_text(json.dumps({"model": settings.embedding_model}), encoding="utf-8")
            print("Embedding model is ready.", flush=True)
        if options.whisper:
            from faster_whisper.utils import download_model
            directory = _model_directory(root, "whisper", settings.whisper_model)
            print(f"Downloading speech model: {settings.whisper_model}", flush=True)
            download_model(settings.whisper_model, output_dir=str(directory))
            print("Speech model is ready.", flush=True)
    except ImportError as exc:
        print(f"Install requirements-ai.txt first. Missing package: {exc.name}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Model preparation failed: {type(exc).__name__}. Check your internet connection and available disk space, then retry.", file=sys.stderr)
        return 1
    print(f"Ollama is separate. Run: ollama pull {settings.ollama_model}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
