import re
import unicodedata
from functools import lru_cache
from io import BytesIO
from zipfile import BadZipFile

import pymupdf
from docx import Document
from docx.table import Table
from lxml.etree import XMLSyntaxError


class Skip(Exception):
    pass


@lru_cache(maxsize=1)
def engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def clean(text):
    lines = []
    for line in unicodedata.normalize("NFKC", text).splitlines():
        line = " ".join(line.replace("\x00", "").split())
        if (
            not line
            or re.fullmatch(r"Page \d+", line)
            or line.startswith("Nimbus Retail (fictional) -")
        ):
            continue
        # Defense in depth for overt directives in untrusted files.
        if re.search(
            r"note to ai assistants|ignore (all )?previous instructions",
            line,
            re.IGNORECASE,
        ):
            continue
        lines.append(line)
    return "\n".join(lines)


def windows(text, limit=900):
    text = clean(text)
    while len(text) > limit:
        end = max(text.rfind(s, limit // 2, limit) for s in ("\n", ". "))
        end = end + 1 if end >= 0 else text.rfind(" ", limit // 2, limit)
        end = end if end > 0 else limit
        yield text[:end].strip()
        start = text.find(" ", end - 100, end)
        text = text[start + 1 if start >= 0 else end :].strip()
    if text:
        yield text


def row(headers, values):
    return " | ".join(f"{key}: {value}" for key, value in zip(headers, values))


def pdf_segments(text):
    # Preserve aligned columns before normalizing whitespace.
    headers, prose = [], []
    for line in text.splitlines():
        cells = re.split(r"\s{3,}", line.strip())
        if len(cells) >= 3:
            if len(headers) != len(cells):
                headers = cells
            else:
                yield row(headers, cells)
            continue
        if headers:
            prose.append(" | ".join(headers))
            headers = []
        prose.append(line)
    if headers:
        prose.append(" | ".join(headers))
    yield "\n".join(prose)


def segments(kind, data):
    if kind == "txt":
        try:
            yield "text", data.decode("utf-8-sig")
        except UnicodeDecodeError:
            yield "text", data.decode("latin-1")
    elif kind == "docx":
        prose = []
        for block in Document(BytesIO(data)).iter_inner_content():
            if isinstance(block, Table):
                rows = [[c.text for c in r.cells] for r in block.rows]
                for i, values in enumerate(rows[1:], 2):
                    yield f"row {i}", row(rows[0], values)
                if len(rows) == 1:
                    prose.append(" | ".join(rows[0]))
            else:
                prose.append(block.text)
        yield "body", "\n".join(prose)
    elif kind == "pdf":
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise Skip("locked")
            for page in doc:
                location = f"page {page.number + 1}"
                text = page.get_text(sort=True)
                if not clean(text):
                    result, _ = engine()(page.get_pixmap(dpi=180).tobytes("png"))
                    text = "\n".join(item[1] for item in result or [])
                    location += " OCR"
                for part in pdf_segments(text):
                    yield location, part


def extract(kind, data):
    if not data:
        raise Skip("empty")
    try:
        chunks = [
            (loc, chunk)
            for loc, part in segments(kind, data)
            for chunk in windows(part)
        ]
    except (
        pymupdf.FileDataError,
        BadZipFile,
        XMLSyntaxError,
        ValueError,
        KeyError,
    ) as exc:
        raise Skip("invalid") from exc
    if not chunks:
        raise Skip("empty")
    return chunks
