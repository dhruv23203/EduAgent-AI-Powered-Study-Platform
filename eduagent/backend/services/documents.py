"""Turn uploads into clean text."""

import base64
import io
import re
from dataclasses import dataclass

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from agents import llm
from config import get_settings

MAX_PAGES = 300
MAX_CHARS = 400_000
IMAGE_TYPES = {b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg", b"RIFF": "image/webp"}
MAX_IMAGE_BYTES = 3 * 1024 * 1024


@dataclass
class Document:
    name: str
    text: str = ""
    image_url: str = ""


def clean(text: str) -> str:
    lines, previous = [], ""
    for raw in text.replace("\x00", " ").splitlines():
        line = re.sub(r"[ \t\u00a0]+", " ", raw).strip()
        if re.fullmatch(r"(page\s*)?\d+(\s*(of|/)\s*\d+)?", line, re.I) or (line and line == previous):
            continue  # page numbers and repeated running headers
        lines.append(line)
        previous = line or previous
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()[:MAX_CHARS]


def read_upload(file: UploadFile) -> Document:
    name = (file.filename or "file").replace("\\", "/").split("/")[-1][:120]
    limit = get_settings().max_upload_mb
    data = file.file.read(limit * 1024 * 1024 + 1)
    if len(data) > limit * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"{name} is larger than {limit} MB. Please upload a smaller file.")
    for magic, mime in IMAGE_TYPES.items():
        if data.startswith(magic):
            if len(data) > MAX_IMAGE_BYTES:
                raise HTTPException(status_code=413, detail=f"{name} is too large. Photos can be up to 3 MB.")
            return Document(name, image_url=f"data:{mime};base64,{base64.b64encode(data).decode()}")
    if data.lstrip()[:5] == b"%PDF-":
        return Document(name, text=_pdf_text(name, data))
    try:
        return Document(name, text=clean(data.decode("utf-8")))
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=415, detail=f"{name} is not supported. Use a PDF, a text file, or a photo (JPG, PNG, WebP).") from exc


def _pdf_text(name: str, data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise HTTPException(status_code=422, detail=f"{name} is password-protected. Please upload an unlocked copy.")
        pages, size = [], 0
        for page in reader.pages[:MAX_PAGES]:
            pages.append(page.extract_text() or "")
            size += len(pages[-1])
            if size > MAX_CHARS:
                break
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        raise HTTPException(status_code=422, detail=f"{name} could not be read. The PDF may be damaged.") from exc
    return clean("\n".join(pages))


def study_text(user_id: str, file: UploadFile) -> str:
    """Text for planning and retrieval. Photos of a syllabus are transcribed by the vision model."""
    document = read_upload(file)
    text = document.text
    if document.image_url:
        try:
            text = clean(
                llm.complete(
                    user_id,
                    "Transcribe study material exactly. Output only the text in the image, keeping headings and line breaks.",
                    [{"role": "user", "content": [{"type": "text", "text": "Transcribe this page."}, {"type": "image_url", "image_url": {"url": document.image_url}}]}],
                    model=get_settings().groq_vision_model,
                    temperature=0,
                )
            )
        except llm.AIError as exc:
            raise HTTPException(status_code=503, detail=f"{document.name} could not be read. {exc} You can also paste the text.") from exc
    if len(text) < 20:
        raise HTTPException(
            status_code=422,
            detail=f"No readable text was found in {document.name}. If it is a scan, upload photos of the pages or paste the topics instead.",
        )
    return text
