from io import BytesIO

from docx import Document
import pytest

from app.rag.ingestion.loader import load_document


def test_load_txt():
    assert load_document(b"hello\nworld", ".txt") == "hello\nworld"


def test_reject_empty_text():
    with pytest.raises(ValueError, match="no extractable text"):
        load_document(b"  ", ".txt")


def test_reject_unsupported_extension():
    with pytest.raises(ValueError, match="Unsupported file type"):
        load_document(b"test", ".exe")


def test_load_docx():
    document = Document()
    document.add_paragraph("Learning")
    stream = BytesIO()
    document.save(stream)
    assert load_document(stream.getvalue(), ".docx") == "Learning"


def test_reject_non_pdf_content_with_pdf_extension():
    with pytest.raises(ValueError, match="PDF file signature"):
        load_document(b"this is not a PDF", ".pdf")


def test_reject_non_docx_content_with_docx_extension():
    with pytest.raises(ValueError, match="DOCX"):
        load_document(b"not a zip archive", ".docx")


def test_reject_non_utf8_text():
    with pytest.raises(ValueError, match="UTF-8"):
        load_document(b"\xff\xfe\xfa", ".txt")
