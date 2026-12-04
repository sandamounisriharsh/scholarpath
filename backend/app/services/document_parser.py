from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from pypdf import PdfReader

try:
    from docx import Document as DocxDocument  # type: ignore
except ImportError:  # e.g., lxml blocked by Windows Application Control
    DocxDocument = None


SUPPORTED_ACADEMIC_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
SUPPORTED_RESUME_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass
class ExtractedSection:
    """A logical page or section extracted from an uploaded document."""

    label: str
    text: str


@dataclass
class TextChunk:
    """Chunked passage ready for embedding and citation."""

    chunk_index: int
    page_or_section: str
    content: str


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_docx_via_zipfile(data: bytes) -> List[ExtractedSection]:
    """Pure-Python fallback DOCX parser using zipfile + xml.etree.ElementTree."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    sections: List[ExtractedSection] = []
    current_heading = "Section 1"
    buffer: List[str] = []
    saw_heading = False

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        if "word/document.xml" not in zf.namelist():
            return []
        xml_bytes = zf.read("word/document.xml")

    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", ns)
    if body is None:
        return []

    for child in body:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            texts = [t.text for t in child.findall(".//w:t", ns) if t.text]
            para_text = "".join(texts).strip()
            if not para_text:
                continue
            p_style = child.find("./w:pPr/w:pStyle", ns)
            style_val = (
                p_style.attrib.get(f"{{{ns['w']}}}val", "").lower()
                if p_style is not None
                else ""
            )
            if "heading" in style_val:
                if buffer:
                    sections.append(
                        ExtractedSection(
                            label=current_heading,
                            text=_normalize_whitespace("\n".join(buffer)),
                        )
                    )
                    buffer = []
                current_heading = para_text[:80]
                saw_heading = True
            else:
                buffer.append(para_text)
        elif tag == "tbl":
            rows_text = []
            for tr in child.findall("./w:tr", ns):
                cells = []
                for tc in tr.findall("./w:tc", ns):
                    cell_text = " ".join(
                        "".join(t.text for t in p.findall(".//w:t", ns) if t.text).strip()
                        for p in tc.findall("./w:p", ns)
                    ).strip()
                    if cell_text:
                        cells.append(cell_text)
                if cells:
                    rows_text.append(" | ".join(cells))
            if rows_text:
                buffer.append("\n".join(rows_text))

    if buffer:
        sections.append(
            ExtractedSection(
                label=current_heading if (sections or saw_heading) else "Body",
                text=_normalize_whitespace("\n".join(buffer)),
            )
        )
    return sections


def extract_sections(filename: str, data: bytes) -> Tuple[str, List[ExtractedSection]]:
    """Extract text sections with page/section metadata from PDF, DOCX, TXT, or MD bytes."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        sections: List[ExtractedSection] = []
        for idx, page in enumerate(reader.pages, start=1):
            page_text = _normalize_whitespace(page.extract_text() or "")
            if page_text:
                sections.append(ExtractedSection(label=f"p. {idx}", text=page_text))
        return "pdf", sections

    if ext == ".docx":
        if DocxDocument is None:
            return "docx", _extract_docx_via_zipfile(data)

        doc = DocxDocument(io.BytesIO(data))
        sections = []
        current_heading = "Section 1"
        buffer: List[str] = []
        section_counter = 1

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if style_name.startswith("heading"):
                if buffer:
                    sections.append(
                        ExtractedSection(
                            label=current_heading,
                            text=_normalize_whitespace("\n".join(buffer)),
                        )
                    )
                    buffer = []
                current_heading = text[:80]
                section_counter += 1
            else:
                buffer.append(text)

        for t_idx, table in enumerate(doc.tables, start=1):
            rows_text = []
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    rows_text.append(" | ".join(cells))
            if rows_text:
                buffer.append(f"[Table {t_idx}]\n" + "\n".join(rows_text))

        if buffer:
            sections.append(
                ExtractedSection(
                    label=current_heading if sections or section_counter > 1 else "Body",
                    text=_normalize_whitespace("\n".join(buffer)),
                )
            )
        return "docx", sections

    if ext in {".txt", ".md"}:
        decoded = data.decode("utf-8", errors="replace")
        if ext == ".md":
            sections = []
            current_heading = "Intro"
            buffer = []
            for line in decoded.splitlines():
                heading_match = re.match(r"^(#{1,4})\s+(.+)$", line.strip())
                if heading_match:
                    if buffer:
                        body = _normalize_whitespace("\n".join(buffer))
                        if body:
                            sections.append(ExtractedSection(label=current_heading, text=body))
                        buffer = []
                    current_heading = heading_match.group(2).strip()[:80]
                else:
                    buffer.append(line)
            if buffer:
                body = _normalize_whitespace("\n".join(buffer))
                if body:
                    sections.append(ExtractedSection(label=current_heading, text=body))
            return "md", sections

        normalized = _normalize_whitespace(decoded)
        sections = [ExtractedSection(label="Document", text=normalized)] if normalized else []
        return "txt", sections

    raise ValueError(f"Unsupported file extension: '{ext}'")


def extract_full_text(filename: str, data: bytes) -> Tuple[str, str, int]:
    """Return (file_type, full_text, page_or_section_count) for a document."""
    file_type, sections = extract_sections(filename, data)
    full_text = "\n\n".join(s.text for s in sections if s.text)
    return file_type, full_text, len(sections)


def chunk_sections(
    sections: List[ExtractedSection],
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> List[TextChunk]:
    """Split extracted sections into overlapping text chunks preserving section labels."""
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks: List[TextChunk] = []
    chunk_idx = 0
    step = chunk_size - chunk_overlap

    for section in sections:
        text = section.text.strip()
        if not text:
            continue
        if len(text) <= chunk_size:
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    page_or_section=section.label,
                    content=text,
                )
            )
            chunk_idx += 1
            continue

        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if end < len(text):
                boundary = max(
                    text.rfind("\n", start + int(chunk_size * 0.6), end),
                    text.rfind(". ", start + int(chunk_size * 0.6), end),
                    text.rfind(" ", start + int(chunk_size * 0.6), end),
                )
                if boundary > start:
                    end = boundary + 1

            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_or_section=section.label,
                        content=piece,
                    )
                )
                chunk_idx += 1

            if end >= len(text):
                break
            next_start = max(end - chunk_overlap, start + step)
            start = next_start

    return chunks
