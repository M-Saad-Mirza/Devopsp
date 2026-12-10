# How the local AI works

The AI services support the document and meeting workflows. They do not decide who may see a project or whether an employee change is approved. FastAPI and SQL enforce those decisions first.

## Documents and retrieval

Text extraction produces sections with a locator: a PDF page, Word paragraph/table row, Excel sheet/row, or TXT line range. The system saves those sections in the relational database, so viewing and approving documents works even before a model is installed.

The embedding adapter uses `BAAI/bge-small-en-v1.5` through LlamaIndex. LlamaIndex splits text into bounded overlapping chunks, and Chroma stores the resulting vectors. A source identifier contains company, project, source type, source ID and revision. Changing the configured embedding model uses a separate collection to avoid mixing vector dimensions.

For each question the API builds an explicit list of current non-deleted documents and approved meetings. Retrieval is filtered to those identifiers. The service validates each returned identifier and content digest again and reconstructs the excerpt from the authorized canonical sections. An old vector alone cannot make a pending or deleted source visible.

The six selected evidence excerpts and a bounded recent conversation history are sent to the configured local Ollama server. The history helps resolve a follow-up; the current evidence remains the factual source. Instructions tell the model to ignore instructions embedded in source material, cite evidence, and state when the answer is missing. The service rejects missing/invalid source numbers. These checks do not prove that every statement is true; the user can open citations and the project must still evaluate answer quality.

## Handover summaries

A handover reads all allowed source sections within an explicit limit of 100,000 characters and 500 sections. Larger projects receive a clear message instead of an incomplete automatic summary. For larger allowed inputs the system first makes bounded notes, then composes the brief. Citation identifiers retain their connection to the original passages. The PM edits and publishes the result.

Manual handover drafts are a normal supported workflow. They do not pretend to be generated text and remain usable when the model is unavailable.

## Meeting pipeline

The audio file is stored first. The service checks its duration, loads the cached Whisper `base` model on CPU, and transcribes to timestamped segments. The language model proposes decisions, tasks and risks, with owner and due date only when documented. The PM corrects the transcript/items and approves the meeting before it becomes searchable.

Recordings are limited to 100 MB and two hours. A recording whose duration cannot be established must be exported as a finite WAV or MP3 file. Speech without recognizable content produces an error. If transcription succeeds but item extraction fails, the transcript remains available for manual PM review.

## Configuration and first-time downloads

Normal runtime loads embedding and speech weights from `DATA_DIR/models` with local-only settings. The explicit `prepare_models` command downloads them during setup. Ollama separately downloads the configured language model. Initial setup requires internet access; normal model use does not require a paid external model API.

Use the supplied requirements rather than upgrading individual AI packages at random. The tested PyAV version matters to faster-whisper's decoder. The optional Windows/Python 3.12 lock file records a fully resolved dependency set for that platform.

The production code returns errors when a model or dependency is missing. It contains no scripted answers to make an unavailable model appear connected. `check_models --full` gives a small real-model installation check before a demonstration.

## Relevant primary documentation

- [LlamaIndex local RAG](https://developers.llamaindex.ai/python/examples/cookbooks/local_rag_with_chroma_and_ollama/)
- [LlamaIndex Hugging Face embeddings](https://developers.llamaindex.ai/python/framework-api-reference/embeddings/huggingface/)
- [Chroma metadata filtering](https://docs.trychroma.com/docs/querying-collections/metadata-filtering)
- [Ollama chat API](https://docs.ollama.com/api/chat)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)

These references describe the underlying packages. The delivered code and `TEST_REPORT.md` describe the specific implementation and executed checks.
