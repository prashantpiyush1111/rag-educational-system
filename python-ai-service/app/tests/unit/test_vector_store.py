from unittest.mock import patch

import pytest

from app.rag.core.vector_store import (
    delete_document,
    list_documents,
    store_embeddings,
)


def test_upsert_stores_user_metadata_and_replaces_stale_chunks():
    chunks = [
        {"id": "file:0", "source": "file.txt", "text": "hello", "embedding": [0.1, 0.2]},
    ]
    with patch("app.rag.core.vector_store.get_collection") as get_collection:
        collection = get_collection.return_value
        collection.get.return_value = {"ids": ["old-id"], "metadatas": [{}]}

        store_embeddings(chunks, user_id="42")

        args = collection.upsert.call_args.kwargs
        assert args["metadatas"][0]["user_id"] == "42"
        assert collection.delete.call_args.kwargs == {"ids": ["old-id"]}
        collection.get.assert_called_once_with(
            where={"$and": [{"source": "file.txt"}, {"user_id": "42"}]},
            include=["metadatas"],
        )


def test_existing_vectors_are_not_deleted_when_upsert_fails():
    chunks = [
        {"id": "file:0", "source": "file.txt", "text": "hello", "embedding": [0.1, 0.2]},
    ]
    with patch("app.rag.core.vector_store.get_collection") as get_collection:
        collection = get_collection.return_value
        collection.get.return_value = {"ids": ["old-id"], "metadatas": [{}]}
        collection.upsert.side_effect = RuntimeError("storage unavailable")

        with pytest.raises(RuntimeError, match="storage unavailable"):
            store_embeddings(chunks, user_id="42")

        collection.delete.assert_not_called()


def test_same_chunk_ids_are_not_deleted_after_upsert():
    chunks = [
        {"id": "file:0", "source": "file.txt", "text": "hello", "embedding": [0.1, 0.2]},
    ]
    with patch("app.rag.core.vector_store.get_collection") as get_collection:
        collection = get_collection.return_value
        collection.get.return_value = {"ids": []}

        store_embeddings(chunks, user_id="42")

        collection.delete.assert_not_called()


def test_list_documents_includes_chunk_count():
    with patch("app.rag.core.vector_store.get_collection") as get_collection:
        get_collection.return_value.get.return_value = {
            "metadatas": [{"source": "a.pdf"}, {"source": "a.pdf"}]
        }
        result = list_documents("42")
        assert result[0]["chunks_created"] == 2


def test_delete_is_scoped_by_owner():
    with patch("app.rag.core.vector_store.get_collection") as get_collection:
        delete_document("a.pdf", "42")
        assert get_collection.return_value.delete.call_args.kwargs["where"] == {
            "$and": [{"source": "a.pdf"}, {"user_id": "42"}]
        }
