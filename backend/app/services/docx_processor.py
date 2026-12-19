import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.core.config import UPLOAD_DIR


logger = logging.getLogger(__name__)
PROCESSED_DIR = UPLOAD_DIR.parent / "processed"


def extract_docx(document_id: str, docx_path: Path) -> dict:
    document_id = str(UUID(document_id))
    if not docx_path.exists():
        raise FileNotFoundError("Uploaded DOCX document was not found.")

    docx_document = Document(str(docx_path))
    sections = []
    tables = []
    content_order = []
    for order, child in enumerate(docx_document.element.body.iterchildren()):
        if isinstance(child, CT_P):
            paragraph = Paragraph(child, docx_document)
            text = paragraph.text.strip()
            if not text:
                continue
            style_name = paragraph.style.name if paragraph.style else "Normal"
            element_type = "heading" if style_name.startswith(("Heading", "Title")) else "paragraph"
            section = {
                "element_type": element_type,
                "style": style_name,
                "text": text,
                "page_number": None,
                "document_order": order,
            }
            sections.append(section)
            content_order.append(section)
        elif isinstance(child, CT_Tbl):
            table = Table(child, docx_document)
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            table_data = {
                "table_id": len(tables) + 1,
                "rows": rows,
                "columns": rows[0] if rows else [],
                "total_rows": len(rows),
                "total_columns": len(rows[0]) if rows else 0,
                "document_order": order,
            }
            tables.append(table_data)
            content_order.append(table_data)

    properties = docx_document.core_properties
    metadata = {
        "title": properties.title,
        "author": properties.author,
        "subject": properties.subject,
        "keywords": properties.keywords,
        "created_at": properties.created.isoformat() if properties.created else None,
        "modified_at": properties.modified.isoformat() if properties.modified else None,
    }
    extracted_data = {
        "document_id": document_id,
        "document_name": docx_path.name,
        "document_type": "DOCX",
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata,
        "pages": [],
        "structured_content": {
            "sections": sections,
            "tables": tables,
            "total_sections": len(sections),
            "total_tables": len(tables),
        },
        "statistics": {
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

    markdown_lines = [f"# {metadata['title'] or docx_path.stem}", ""]
    for content in content_order:
        if "table_id" in content:
            markdown_lines.extend([
                f"### Table {content['table_id']}",
                "",
                json.dumps(content["rows"], ensure_ascii=False),
                "",
            ])
        elif content["element_type"] == "heading":
            markdown_lines.extend([f"## {content['text']}", ""])
        else:
            markdown_lines.extend([content["text"], ""])
    markdown_path.write_text("\n".join(markdown_lines), encoding="utf-8")

    logger.info("DOCX extraction completed: %s", document_id)
    return {
        "document_id": document_id,
        "status": "processed",
        "metadata": metadata,
        "statistics": extracted_data["statistics"],
        "output_files": {"json": str(json_path), "markdown": str(markdown_path)},
    }
