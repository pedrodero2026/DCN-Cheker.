"""Extração de texto de arquivos PDF e DOCX."""
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader


class ExtractionError(Exception):
    pass


def _from_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("O PDF está protegido por senha.")
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:  # pypdf lança vários tipos de erro
        raise ExtractionError(f"Não foi possível ler o PDF: {exc}") from exc
    return "\n\n".join(p for p in pages if p)


def _from_docx(data: bytes) -> str:
    try:
        doc = Document(BytesIO(data))
    except Exception as exc:
        raise ExtractionError(f"Não foi possível ler o DOCX: {exc}") from exc

    parts: list[str] = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    # Tabelas (questões de múltipla escolha às vezes ficam em tabelas).
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def extract_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        text = _from_pdf(data)
    elif ext == ".docx":
        text = _from_docx(data)
    else:
        raise ExtractionError("Formato não suportado. Envie um arquivo .pdf ou .docx.")

    text = text.strip()
    if len(text) < 20:
        raise ExtractionError(
            "Quase nenhum texto foi extraído. Se o PDF for escaneado (imagem), "
            "converta para texto com OCR antes de enviar."
        )
    return text
