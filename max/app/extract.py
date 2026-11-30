"""Turn uploaded files into Claude content blocks."""
import base64
from pathlib import Path

from . import config

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


class UnsupportedFile(ValueError):
    pass


def media_type_for(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(config.ALLOWED_EXTENSIONS))
        raise UnsupportedFile(f"{filename}: file type not supported. Allowed: {allowed}")
    return config.ALLOWED_EXTENSIONS[ext]


def kind_for(media_type: str) -> str:
    return "photo" if media_type in IMAGE_TYPES else "document"


def _docx_text(path: Path) -> str:
    import docx

    d = docx.Document(str(path))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for ti, table in enumerate(d.tables, 1):
        parts.append(f"\n[Table {ti}]")
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            parts.append(" | ".join(cells))
    return "\n".join(parts)


def _xlsx_text(path: Path) -> str:
    import openpyxl

    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    parts = []
    for ws in wb.worksheets:
        parts.append(f"\n[Sheet: {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            if any(v is not None and str(v).strip() for v in row):
                parts.append(" | ".join("" if v is None else str(v) for v in row))
    return "\n".join(parts)


def to_blocks(path: Path, media_type: str, label: str) -> list[dict]:
    """Content blocks for one file, preceded by a label so Claude can refer to it by name."""
    header = {"type": "text", "text": f"--- File: {label} ---"}
    data = path.read_bytes()
    if media_type == "application/pdf":
        b64 = base64.standard_b64encode(data).decode()
        return [header, {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": b64}, "title": label}]
    if media_type in IMAGE_TYPES:
        b64 = base64.standard_b64encode(data).decode()
        return [header, {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": b64}}]
    if path.suffix.lower() == ".docx":
        text = _docx_text(path)
    elif path.suffix.lower() == ".xlsx":
        text = _xlsx_text(path)
    else:
        text = data.decode("utf-8", errors="replace")
    if not text.strip():
        text = "(No readable text found in this file.)"
    return [header, {"type": "text", "text": text}]
