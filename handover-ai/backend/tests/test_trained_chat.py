import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.services.ai import AIError, LocalAI, NO_ANSWER
from app.services.trained import TrainedModel, supported, CONTEXT_LIMIT, NEW_TOKENS
from test_ai_safety import attach_components


def service(tmp_path):
    return LocalAI(SimpleNamespace(data_dir=tmp_path, chat_provider="trained", ollama_fallback=False))


def source(text="The release is 22 January 2027. Sara owns testing."):
    return {"company_id": 1, "project_id": 2, "source_type": "document", "source_id": 3,
            "revision": 4, "title": "Release", "sections": [{"text": text, "locator": "Page 2"}]}


def test_trained_citation_and_retrieval(tmp_path):
    ai = service(tmp_path)
    attach_components(ai)
    ai._trained = SimpleNamespace(answer=lambda q, c: ("Sara", c[0]))
    result = ai.answer("Who owns testing?", [source()], [])
    assert result["answer"] == "Sara [1]"
    assert result["citations"][0]["source_id"] == 3
    assert result["indexed_sources"][0]["revision"] == 4


def test_abstention_and_fallback_are_explicit(tmp_path, monkeypatch):
    ai = service(tmp_path)
    attach_components(ai)
    ai._trained = SimpleNamespace(answer=lambda q, c: None)
    monkeypatch.setattr(ai, "_ollama_answer", lambda *args: {"answer": "fallback"})
    assert ai.answer("Unknown?", [source()], [])["answer"] == NO_ANSWER
    ai.settings.ollama_fallback = True
    assert ai.answer("Unknown?", [source()], [])["answer"] == "fallback"
    assert ai.answer("Unknown?", [], [])["answer"] == NO_ANSWER


def test_span_guard():
    assert supported("22 January 2027.", "Release is 22 January 2027.")
    assert not supported("22 January 2028.", "Release is 22 January 2027.")
    assert not supported("Sara [5]", "Sara owns testing.")
    assert not supported("No answer", "No answer has been recorded.")


@pytest.mark.skipif(not os.getenv("HANDOVER_TEST_BASE"), reason="Set HANDOVER_TEST_BASE to a downloaded Qwen base")
def test_real_adapter_retrieval_and_context_windows(tmp_path):
    ai = service(tmp_path)
    ai.settings.trained_base_dir = Path(os.environ["HANDOVER_TEST_BASE"])
    ai.settings.trained_adapter_dir = Path(__file__).resolve().parents[3] / "fine_tuning/trained/adapter"
    attach_components(ai)
    result = ai.answer("What is the release date?", [source()], [])
    assert "22 January 2027" in result["answer"], result
    assert result["citations"][0]["locator"] == "Page 2"
    windows = list(ai._trained.windows("Project status is green. " * 500 + "Final marker.", "What is the status?"))
    assert len(windows) > 1 and "Final marker" in windows[-1][0]
    assert all(len(ids) + NEW_TOKENS <= CONTEXT_LIMIT for _, ids in windows)
    with pytest.raises(AIError, match="too long"):
        list(ai._trained.windows("Some evidence", "question " * 600))


@pytest.mark.skipif(not os.getenv("HANDOVER_TEST_BASE"), reason="Set HANDOVER_TEST_BASE to a downloaded Qwen base")
def test_authenticated_chat_with_real_adapter(api, uploaded, monkeypatch, tmp_path):
    from app.routers import knowledge
    ai = service(tmp_path)
    ai.settings.trained_base_dir = Path(os.environ["HANDOVER_TEST_BASE"])
    ai.settings.trained_adapter_dir = Path(__file__).resolve().parents[3] / "fine_tuning/trained/adapter"
    embedding_data = os.getenv("HANDOVER_TEST_EMBEDDING_DATA")
    if embedding_data:
        # Use actual local embedding weights and a fresh Chroma index in this test.
        ai.settings.embedding_model = "BAAI/bge-small-en-v1.5"
        (tmp_path / "models").symlink_to(Path(embedding_data) / "models", target_is_directory=True)
    else:
        attach_components(ai)
    monkeypatch.setattr(knowledge, "get_ai", lambda: ai)
    c = api.call("POST", f"/projects/{api.project_id}/chats", json={})
    assert c.status_code == 201, c.text
    path = f"/chats/{c.json()['id']}"
    response = api.call("POST", path + "/messages", json={"content": "What day is the original release?"})
    assert response.status_code == 201, response.text
    assert "Friday" in response.json()["content"], response.text
    assert response.json()["citations"][0]["source_id"] == uploaded["id"]
    assert api.call("GET", path, as_user="outsider").status_code == 404
    assert len(api.call("GET", path).json()["messages"]) == 2
