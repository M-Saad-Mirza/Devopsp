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
    parser.add_argument("--trained", action="store_true", help="Download the exact Qwen base for the trained adapter")
    options = parser.parse_args()
    if not options.embeddings and not options.whisper and not options.trained:
        parser.error("Choose --embeddings, --whisper, or --trained.")
    settings = get_settings()
    from pathlib import Path
    root = Path(settings.data_dir)
    try:
        if options.trained:
            from huggingface_hub import snapshot_download
            from app.services.trained import BASE_ID, paths, ready
            directory, _ = paths(settings)
            if not ready(settings):
                print(f"Downloading trained chatbot base: {BASE_ID}", flush=True)
                snapshot_download(BASE_ID, local_dir=str(directory), allow_patterns=[
                    "config.json", "generation_config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
                    "vocab.json", "merges.txt", "special_tokens_map.json"])
            if not ready(settings):
                raise RuntimeError("Base model or repository adapter is missing.")
            print("Trained chatbot files are ready.", flush=True)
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
    print(f"Ollama is optional for chat; required for summary and meeting item generation. Run: ollama pull {settings.ollama_model}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
