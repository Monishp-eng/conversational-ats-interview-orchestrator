import pytest

from backend.agents.rag import service


def test_ingestion_fails_when_milvus_is_unavailable(monkeypatch):
    monkeypatch.setattr(service, "_milvus_online", False)
    monkeypatch.setattr(service, "_milvus_collection", None)
    monkeypatch.setattr(service, "initialize_milvus", lambda: None)

    with pytest.raises(RuntimeError, match="Milvus is unavailable"):
        service.ingest_document("Resume", "Python and FastAPI experience.", "candidate-1")


def test_ingestion_reports_success_only_after_milvus_insert(monkeypatch):
    monkeypatch.setattr(service, "_milvus_online", True)
    monkeypatch.setattr(service, "_milvus_collection", object())
    monkeypatch.setattr(service, "split_text", lambda _: ["first chunk", "second chunk"])
    monkeypatch.setattr(service, "embed_many", lambda _: [[0.1] * 384, [0.2] * 384])
    monkeypatch.setattr(service, "insert_with_partition", lambda *_: 2)

    result = service.ingest_document("Resume", "Python and FastAPI experience.", "candidate-1")

    assert result["status"] == "stored_in_milvus"
    assert result["storage"] == "milvus"
    assert result["chunks_ingested"] == 2
