import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from pptx.enum.shapes import PP_PLACEHOLDER
from pptx import Presentation

from app.core.config import UPLOAD_DIR


logger = logging.getLogger(__name__)
PROCESSED_DIR = UPLOAD_DIR.parent / "processed"


def extract_pptx(document_id: str, pptx_path: Path) -> dict:
    document_id = str(UUID(document_id))
    if not pptx_path.exists():
        raise FileNotFoundError("Uploaded PPTX document was not found.")

    presentation = Presentation(str(pptx_path))
    sections = []
    tables = []
    slides = []

    for slide_number, slide in enumerate(presentation.slides, start=1):
        slide_content = []
        for shape_order, shape in enumerate(slide.shapes):
            if shape.has_table:
                table_rows = [
                    [cell.text.strip() for cell in row.cells]
                    for row in shape.table.rows
                ]
                tables.append({
                    "table_id": len(tables) + 1,
                    "slide_number": slide_number,
                    "shape_order": shape_order,
                    "rows": table_rows,
                    "columns": table_rows[0] if table_rows else [],
                    "total_rows": len(table_rows),
                    "total_columns": len(table_rows[0]) if table_rows else 0,
                })
                slide_content.append({"table_id": len(tables)})
                continue

            if not shape.has_text_frame:
                continue
            text = shape.text.strip()
            if not text:
                continue
            is_title = (
                shape.is_placeholder
                and shape.placeholder_format.type == PP_PLACEHOLDER.TITLE
            )
            section = {
                "element_type": "heading" if is_title else "paragraph",
                "text": text,
                "page_number": slide_number,
                "shape_order": shape_order,
            }
            sections.append(section)
            slide_content.append(section)

        slides.append({
            "slide_number": slide_number,
            "text": "\n\n".join(
                item["text"] for item in slide_content if "text" in item
            ),
            "content": slide_content,
        })

    properties = presentation.core_properties
    metadata = {
        "title": properties.title,
        "author": properties.author,
        "subject": properties.subject,
        "keywords": properties.keywords,
        "slide_count": len(presentation.slides),
    }
    extracted_data = {
        "document_id": document_id,
        "document_name": pptx_path.name,
        "document_type": "PPTX",
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata,
        "pages": slides,
        "structured_content": {
            "sections": sections,
            "tables": tables,
            "total_sections": len(sections),
            "total_tables": len(tables),
        },
        "statistics": {
            "total_pages": len(slides),
            "total_sections": len(sections),
            "total_tables": len(tables),
            "total_characters": sum(len(section["text"]) for section in sections),
        },
    }

    output_directory = PROCESSED_DIR / document_id
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "extracted_data.json"
    markdown_path = output_directory / "extracted_content.md"
    json_path.write_text(json.dumps(extracted_data, indent=2, ensure_ascii=False), encoding="utf-8")

    markdown_lines = [f"# {metadata['title'] or pptx_path.stem}", ""]
    for slide in slides:
        markdown_lines.extend([f"## Slide {slide['slide_number']}", ""])
        for item in slide["content"]:
            if "table_id" in item:
                table = tables[item["table_id"] - 1]
                markdown_lines.extend([
                    f"### Table {table['table_id']}",
                    "",
                    json.dumps(table["rows"], ensure_ascii=False),
                    "",
                ])
            elif item["element_type"] == "heading":
                markdown_lines.extend([f"### {item['text']}", ""])
            else:
                markdown_lines.extend([item["text"], ""])
    markdown_path.write_text("\n".join(markdown_lines), encoding="utf-8")

    logger.info("PPTX extraction completed: %s", document_id)
    return {
        "document_id": document_id,
        "status": "processed",
        "metadata": metadata,
        "statistics": extracted_data["statistics"],
        "output_files": {"json": str(json_path), "markdown": str(markdown_path)},
    }
