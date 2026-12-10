"""Check local models after installation; optionally exercise real grounded Q&A.

    python -m app.services.check_models
    python -m app.services.check_models --full
    python -m app.services.check_models --audio path/to/meeting.wav
"""
import argparse
import json
from pathlib import Path
import sys
import uuid

from app.services.ai import AIError, get_ai, source_key


def main():
    parser = argparse.ArgumentParser(description="Verify the configured local Handover AI models.")
    parser.add_argument("--full", action="store_true", help="Run real embedding, retrieval and Ollama inference on a tiny temporary source")
    parser.add_argument("--audio", type=Path, help="Transcribe a local audio sample with the real speech model")
    args = parser.parse_args()
    ai = get_ai()
    health = ai.health()
    print(json.dumps(health, indent=2))
    source = None
    try:
        if args.full:
            if health["ollama"] != "online" or health["model"] != "ready":
                raise AIError(f"Start Ollama and pull {ai.settings.ollama_model} before running the full check.")
            # Negative IDs are reserved for this isolated diagnostic, never SQL project IDs.
            source = {"company_id": -1, "project_id": -1, "source_type": "document",
                      "source_id": -int(uuid.uuid4().hex[:12], 16), "revision": 1,
                      "title": "Installation check", "sections": [{
                          "text": "The installation-check project's release date is 22 January 2027. Sara owns regression testing.",
                          "locator": "Check paragraph 1"}]}
            print("Checking real embedding, retrieval and local text generation…", flush=True)
            result = ai.answer("What is this project's release date?", [source], [])
            if not result["citations"] or "22" not in result["answer"] or "2027" not in result["answer"]:
                raise AIError("The model connected, but the sample answer did not pass the factual check. Review the model configuration and retry.")
            print("Grounded Q&A passed: the expected date was returned with a source citation.")
        if args.audio:
            if not args.audio.is_file():
                raise AIError("The audio path does not exist.")
            transcript = ai.transcribe(args.audio)
            print(f"Speech check passed: {len(transcript.splitlines())} timestamped segment(s).")
        if not args.full and not args.audio:
            ready = health["model"] == "ready" and health["embeddings"] == "ready" and health["whisper"] == "ready"
            print("Run with --full to test an actual grounded answer; use --audio to test a recording.")
            return 0 if ready else 1
        return 0
    except AIError as exc:
        print(f"Check failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if source and ai._collection is not None:
            # Remove only this run's diagnostic vectors. Never delete project data.
            ai._collection.delete(where={"source_key": source_key(source)})


if __name__ == "__main__":
    sys.exit(main())
