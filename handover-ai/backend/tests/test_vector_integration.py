"""Real Chroma + LlamaIndex integration; deterministic embeddings isolate indexing.

These checks verify storage/filtering, not the quality of a downloaded model.
They are skipped when optional AI packages are not installed.
"""
import re
from hashlib import sha256
from types import SimpleNamespace

import pytest

from app.services.ai import LocalAI


class DeterministicEmbedding:
    def _encode(self, text):
        vector = [0.0] * 64
        for token in re.findall(r"\w+", text.lower()):
            vector[int.from_bytes(sha256(token.encode()).digest()[:2], "big") % 64] += 1
        norm = sum(x * x for x in vector) ** 0.5 or 1
        return [x / norm for x in vector]
    def get_text_embedding_batch(self, texts, show_progress=False):
        return [self._encode(t) for t in texts]
    def get_query_embedding(self, text):
        return self._encode(text)


def test_real_vector_store_filters_revisions_and_tenants(tmp_path):
    chromadb = pytest.importorskip("chromadb")
    parser = pytest.importorskip("llama_index.core.node_parser")
    from chromadb.config import Settings
    client = chromadb.PersistentClient(path=str(tmp_path / "index"), settings=Settings(anonymized_telemetry=False))
    collection = client.get_or_create_collection("integration", embedding_function=None, metadata={"hnsw:space": "cosine"})
    settings = SimpleNamespace(data_dir=tmp_path, embedding_model="test", whisper_model="test", ollama_model="test", ollama_base_url="http://127.0.0.1:11434")
    ai = LocalAI(settings)
    ai._collection = collection
    ai._embedding = DeterministicEmbedding()
    ai._splitter = parser.SentenceSplitter(chunk_size=280, chunk_overlap=35, tokenizer=lambda text: text.split())
    def source(company, version, text):
        return {"company_id": company, "project_id": 2, "source_type": "document", "source_id": 3,
                "revision": version, "title": "Release", "sections": [{"text": text, "locator": "Page 1"}]}
    old = source(1, 1, "Release is Monday.")
    current = source(1, 2, "Release is Friday.")
    other_company = source(99, 2, "Release secret is Saturday.")
    for item in [old, current, other_company]:
        ai.index_source(item)
    assert collection.count() == 3
    ai.index_source(current)
    assert collection.count() == 3
    result = ai._retrieve("When is release?", [current], [])
    assert len(result) == 1
    assert result[0]["excerpt"] == "Release is Friday."
    assert result[0]["revision"] == 2
