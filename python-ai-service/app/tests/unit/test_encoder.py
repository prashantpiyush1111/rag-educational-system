from unittest.mock import MagicMock, patch

from app.rag.embeddings import encoder
from app.rag.ingestion.processor import chunk_document


def test_processor_output_can_be_embedded():
    model = MagicMock()
    model.encode.return_value = [MagicMock()]

    with patch.object(encoder, "get_embedding_model", return_value=model):
        embedded = encoder.embed_chunks(chunk_document("hello world", source="a.txt"))

    assert embedded[0]["id"] == "a.txt:0"