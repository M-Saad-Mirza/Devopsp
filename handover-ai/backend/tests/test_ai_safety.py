"""Deterministic service tests; test doubles never enter the production app."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.services.ai import AIError, LocalAI, NO_ANSWER, _digest, _timed_sections, source_key


@pytest.fixture
def service(tmp_path):
    return LocalAI(SimpleNamespace(data_dir=tmp_path, embedding_model="test-embedding", whisper_model="test-whisper",
                                   ollama_model="test-model", ollama_base_url="http://127.0.0.1:11434"))


@pytest.fixture
def source():
    return {"company_id": 1, "project_id": 2, "source_type": "document", "source_id": 3, "revision": 4,
            "title": "Roadmap", "sections": [{"text": "Release is Friday. Sara owns testing.", "locator": "Page 2"}]}


class Splitter:
    def split_text(self, text):
        return [text]


class Embedding:
    def get_query_embedding(self, question):
        return [1.0, 0.0]
    def get_text_embedding_batch(self, values, show_progress=False):
        return [[1.0, 0.0] for _ in values]


class Collection:
    def __init__(self):
        self.rows = {}
        self.upserts = 0
        self.extra = []
        self.last_where = None
    def get(self, where, include):
        rows = {k: v for k, v in self.rows.items() if v["source_key"] == where["source_key"]}
        return {"ids": list(rows), "metadatas": list(rows.values())}
    def upsert(self, ids, embeddings, documents, metadatas):
        self.upserts += 1
        self.rows.update(zip(ids, metadatas))
    def delete(self, ids):
        for key in ids:
            self.rows.pop(key, None)
    def query(self, query_embeddings, n_results, where, include):
        self.last_where = where
        # Deliberately ignore the filter to exercise service-side allow-list checks.
        rows = list(self.rows.values()) + self.extra
        return {"metadatas": [rows], "distances": [[0.1] * len(rows)]}


def attach_components(service):
    collection = Collection()
    service._collection, service._embedding, service._splitter = collection, Embedding(), Splitter()
    return collection


def test_reindex_is_idempotent_and_removes_obsolete_chunks(service, source):
    collection = attach_components(service)
    service.index_source(source)
    service.index_source(source)
    assert collection.upserts == 1
    assert len(collection.rows) == 1
    source["sections"][0]["text"] = "Corrected release date is Monday."
    service.index_source(source)
    assert collection.upserts == 2
    assert len(collection.rows) == 1
    assert next(iter(collection.rows.values()))["source_digest"] == _digest(source)


def test_stale_cross_company_and_pending_vectors_cannot_be_used(service, source):
    collection = attach_components(service)
    service.index_source(source)
    stale = deepcopy(source)
    stale["revision"] = 1
    foreign = deepcopy(source)
    foreign["company_id"] = 900
    pending = deepcopy(source)
    pending["source_id"] = 123
    for disallowed in [stale, foreign, pending]:
        service.index_source(disallowed)
    collection.extra = [
        {"source_key": source_key(source), "source_digest": "tampered", "chunk_index": 0, "company_id": 1, "project_id": 2},
        {"source_key": source_key(source), "source_digest": _digest(source), "chunk_index": 0, "company_id": 5, "project_id": 2},
        {"source_key": source_key(source), "source_digest": _digest(source), "chunk_index": 999, "company_id": 1, "project_id": 2},
    ]
    result = service._retrieve("When is release?", [source], [])
    assert len(result) == 1
    assert result[0]["revision"] == 4
    assert result[0]["source_id"] == 3
    assert result[0]["excerpt"] == source["sections"][0]["text"]
    assert {"source_key": {"$in": [source_key(source)]}} in collection.last_where["$and"]


def test_mixed_projects_fail_before_embedding(service, source):
    other = deepcopy(source)
    other["project_id"] = 9
    with pytest.raises(AIError, match="Mixed project"):
        service._retrieve("Question", [source, other], [])


def test_missing_models_have_explicit_failure(service, source):
    with pytest.raises(AIError, match="downloaded"):
        service.index_source(source)
    with pytest.raises(AIError, match="speech model"):
        service.transcribe(service.data_dir / "missing.wav")


def test_empty_sources_are_a_truthful_no_answer_without_model(service):
    assert service.answer("What is the deadline?", [], []) == {"answer": NO_ANSWER, "citations": [], "indexed_sources": []}


def test_invalid_model_citation_is_rejected(service, source, monkeypatch):
    attach_components(service)
    monkeypatch.setattr(service, "_generate", lambda *a, **k: "The deadline is Friday. [99]")
    with pytest.raises(AIError, match="source references"):
        service.answer("When is release?", [source], [])
    monkeypatch.setattr(service, "_generate", lambda *a, **k: "Release is Friday. [1]")
    result = service.answer("When is release?", [source], [])
    assert result["citations"][0]["locator"] == "Page 2"


def test_meeting_timestamps_survive_chunking(source):
    source["source_type"] = "meeting"
    source["sections"] = [{"text": "[00:00:03 – 00:00:09] Ship on Friday.\n[00:01:20 – 00:01:28] Sara tests it.", "locator": "Transcript"}]
    assert list(_timed_sections(source)) == [("Ship on Friday.", "Time 00:00:03 – 00:00:09"), ("Sara tests it.", "Time 00:01:20 – 00:01:28")]


def test_items_validate_and_do_not_invent_dates(service, monkeypatch):
    monkeypatch.setattr(service, "_generate", lambda *a, **k: '{"items":[{"kind":"task","text":"Review PR","owner":"Ali","due_date":"next week"}]}')
    assert service.extract_items("Ali will review the PR.")[0]["due_date"] == ""
    import json
    monkeypatch.setattr(service, "_generate", lambda *a, **k: json.dumps({"items": [{"kind": "task", "text": "Review", "owner": "a" * 200, "due_date": ""}]}))
    assert len(service.extract_items("Long owner name")[0]["owner"]) == 120
    monkeypatch.setattr(service, "_generate", lambda *a, **k: "not json")
    with pytest.raises(AIError, match="invalid meeting items"):
        service.extract_items("Some transcript")


def test_long_transcript_is_batched_without_silent_truncation(service, monkeypatch):
    prompts = []
    def generate(system, prompt, **kwargs):
        prompts.append(prompt)
        return '{"items":[]}'
    monkeypatch.setattr(service, "_generate", generate)
    service.extract_items("first " * 2500 + "\n" + "last " * 2500)
    assert len(prompts) >= 3
    assert "last" in prompts[-1]


def test_summary_covers_all_source_sections_and_renumbers(service, source, monkeypatch):
    source["sections"].append({"text": "A second-page risk: QA sign-off is outstanding.", "locator": "Page 3"})
    prompts = []
    def generate(system, prompt, **kwargs):
        prompts.append(prompt)
        return "## Risks\nQA sign-off is outstanding. [2]"
    monkeypatch.setattr(service, "_generate", generate)
    result = service.summarize([source])
    assert "Release is Friday" in prompts[0]
    assert "second-page risk" in prompts[0]
    assert result["content"].endswith("[1]")
    assert result["citations"][0]["locator"] == "Page 3"


def test_summary_rejects_oversized_context_explicitly(service, source):
    source["sections"] = [{"text": "x" * 100001, "locator": "Large file"}]
    with pytest.raises(AIError, match="too large"):
        service.summarize([source])
