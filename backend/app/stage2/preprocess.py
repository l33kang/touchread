"""Document preprocessing for Stage 2 pipeline.

Prepares OCR output for translation and TTS by structuring the document,
handling reading order, and organizing content into logical units.
"""
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.clean_pdf import build_elements, BuildResult, CleanConfig, Element

log = logging.getLogger(__name__)


@dataclass
class DocumentSection:
    """A logical section of the document (chapter, section, etc.)."""
    title: str
    level: int  # 1=chapter, 2=section, 3=subsection
    elements: list[Element] = field(default_factory=list)
    page_start: int = 1
    page_end: int = 1


@dataclass
class ProcessedDocument:
    """Preprocessed document ready for translation/TTS."""
    document_id: str
    language: str
    sections: list[DocumentSection]
    elements: list[Element]
    metadata: dict = field(default_factory=dict)

    def get_all_text(self) -> str:
        """Get concatenated text of all elements."""
        parts = []
        for section in self.sections:
            if section.title:
                parts.append(section.title)
            for el in section.elements:
                if el.kind in ("paragraph", "heading"):
                    parts.append(el.text)
        return "\n\n".join(parts)

    def get_sentences(self) -> list[str]:
        """Extract sentences from the document."""
        from app.stage2.sentences import segment_sentences
        return segment_sentences(self.get_all_text(), self.language)


def preprocess_document(
    ocr_data: dict,
    document_id: str,
    language: str = "eng",
    config: Optional[CleanConfig] = None,
) -> ProcessedDocument:
    """Preprocess OCR output into a structured document.

    Args:
        ocr_data: OCR output from Stage 1 (with pages, blocks, etc.)
        document_id: Unique document identifier
        language: Document language code
        config: CleanConfig for PDF generation parameters

    Returns:
        ProcessedDocument with sections and elements
    """
    config = config or CleanConfig()
    config.reading_direction = "rtl" if language == "ara" else "ltr"

    # Build elements using Stage 1 clean_pdf logic
    build_result: BuildResult = build_elements(ocr_data, config)

    # Detect document structure (headings -> sections)
    sections = _detect_sections(build_result.elements)

    # If no sections detected, create a single default section
    if not sections:
        sections = [DocumentSection(
            title="Document",
            level=0,
            elements=build_result.elements,
            page_start=1,
            page_end=max((e.source_page for e in build_result.elements), default=1),
        )]

    # Assign page ranges to sections
    _assign_page_ranges(sections)

    # Build metadata
    metadata = {
        "schema_version": 2,
        "source_language": language,
        "total_elements": len(build_result.elements),
        "total_sections": len(sections),
        "page_count": max((e.source_page for e in build_result.elements), default=1),
        "removed_count": len(build_result.removed),
        "flagged_count": len(build_result.flagged),
        "correction_count": len(build_result.corrections),
    }

    return ProcessedDocument(
        document_id=document_id,
        language=language,
        sections=sections,
        elements=build_result.elements,
        metadata=metadata,
    )


def _detect_sections(elements: list[Element]) -> list[DocumentSection]:
    """Detect document sections from heading elements."""
    sections = []
    current_section: Optional[DocumentSection] = None
    heading_stack: list[tuple[int, DocumentSection]] = []  # (level, section)

    for el in elements:
        if el.kind == "heading":
            level = _estimate_heading_level(el)

            # Pop sections at same or deeper level
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()

            # Create new section
            section = DocumentSection(
                title=el.text,
                level=level,
                elements=[],
            )

            if heading_stack:
                # Add as subsection of parent
                parent = heading_stack[-1][1]
                # We'll flatten for now; could build tree if needed
                pass

            heading_stack.append((level, section))
            sections.append(section)
            current_section = section

        elif current_section is not None:
            current_section.elements.append(el)
        else:
            # No section yet - create default
            if not sections:
                sections.append(DocumentSection(
                    title="Document",
                    level=0,
                    elements=[],
                ))
                current_section = sections[0]
            current_section.elements.append(el)

    return sections


def _estimate_heading_level(element: Element) -> int:
    """Estimate heading level from element properties."""
    # Use quality and flags as heuristics
    quality = element.quality or 1.0
    flags = element.flags

    if "low_quality" in flags:
        return 3  # Lower quality -> deeper level

    # Could use font size from geom if available
    # For now, use a simple heuristic
    if quality > 0.9:
        return 1
    elif quality > 0.7:
        return 2
    else:
        return 3


def _assign_page_ranges(sections: list[DocumentSection]) -> None:
    """Assign page start/end to each section."""
    for section in sections:
        if not section.elements:
            continue
        pages = [e.source_page for e in section.elements if e.source_page]
        if pages:
            section.page_start = min(pages)
            section.page_end = max(pages)


def load_ocr_json(json_path: str) -> dict:
    """Load OCR JSON from file."""
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_processed_document(doc: ProcessedDocument, output_path: str) -> None:
    """Save processed document to JSON."""
    data = {
        "document_id": doc.document_id,
        "language": doc.language,
        "metadata": doc.metadata,
        "sections": [
            {
                "title": s.title,
                "level": s.level,
                "page_start": s.page_start,
                "page_end": s.page_end,
                "elements": [
                    {
                        "kind": e.kind,
                        "text": e.text,
                        "source_page": e.source_page,
                        "quality": e.quality,
                        "flags": e.flags,
                        "geom": e.geom,
                    }
                    for e in s.elements
                ],
            }
            for s in doc.sections
        ],
    }
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_processed_document(json_path: str) -> ProcessedDocument:
    """Load processed document from JSON."""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    sections = []
    for s_data in data.get("sections", []):
        elements = []
        for e_data in s_data.get("elements", []):
            elements.append(Element(
                kind=e_data["kind"],
                text=e_data["text"],
                source_page=e_data["source_page"],
                quality=e_data.get("quality"),
                flags=e_data.get("flags", []),
                geom=e_data.get("geom"),
            ))
        sections.append(DocumentSection(
            title=s_data["title"],
            level=s_data["level"],
            elements=elements,
            page_start=s_data.get("page_start", 1),
            page_end=s_data.get("page_end", 1),
        ))

    return ProcessedDocument(
        document_id=data["document_id"],
        language=data["language"],
        sections=sections,
        elements=[e for s in sections for e in s.elements],
        metadata=data.get("metadata", {}),
    )