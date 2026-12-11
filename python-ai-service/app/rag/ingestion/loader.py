from io import BytesIO
from zipfile import BadZipFile, ZipFile

from docx import Document as DocxDocument
from pypdf import PdfReader


def load_document(content: bytes, file_ext: str) -> str:
    extension = file_ext.lower()

    if extension == ".pdf":
        if b"%PDF-" not in content[:1024]:
            raise ValueError("Invalid PDF file signature")
        try:
            reader = PdfReader(BytesIO(content))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as exc:
            raise ValueError("Invalid or unreadable PDF document") from exc
    elif extension == ".txt":
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Text documents must use UTF-8 encoding") from exc
    elif extension == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("Invalid DOCX document structure")
            document = DocxDocument(BytesIO(content))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        except (BadZipFile, KeyError, OSError) as exc:
            raise ValueError("Invalid or unreadable DOCX document") from exc
    else:
        raise ValueError(f"Unsupported file type: {extension}")

    if not text.strip():
        raise ValueError("Document contains no extractable text")
    return text
