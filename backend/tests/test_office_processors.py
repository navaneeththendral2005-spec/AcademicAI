import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from docx import Document
from pptx import Presentation

from app.services import docx_processor, pptx_processor


class OfficeProcessorTests(unittest.TestCase):
    def test_docx_extracts_headings_paragraphs_tables_and_outputs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "notes.docx"
            document = Document()
            document.add_heading("Cell Biology", level=1)
            document.add_paragraph("Cells contain genetic material.")
            table = document.add_table(rows=2, cols=2)
            table.cell(0, 0).text = "Term"
            table.cell(0, 1).text = "Meaning"
            table.cell(1, 0).text = "DNA"
            table.cell(1, 1).text = "Genetic material"
            document.add_paragraph("After the table.")
            document.save(source)

            with patch.object(docx_processor, "PROCESSED_DIR", root / "processed"):
                result = docx_processor.extract_docx(str(uuid4()), source)

            data = json.loads(Path(result["output_files"]["json"]).read_text(encoding="utf-8"))
            markdown = Path(result["output_files"]["markdown"]).read_text(encoding="utf-8")

        self.assertEqual(data["document_type"], "DOCX")
        self.assertEqual(data["statistics"]["total_tables"], 1)
        self.assertEqual(data["structured_content"]["tables"][0]["rows"][1][0], "DNA")
        self.assertIn("## Cell Biology", markdown)
        self.assertLess(markdown.index("DNA"), markdown.index("After the table."))

    def test_pptx_extracts_slide_text_and_tables(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "lecture.pptx"
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[1])
            slide.shapes.title.text = "Neural Networks"
            slide.placeholders[1].text = "Layers learn representations."
            table = slide.shapes.add_table(2, 2, 0, 0, 4_000_000, 1_000_000).table
            table.cell(0, 0).text = "Layer"
            table.cell(0, 1).text = "Role"
            table.cell(1, 0).text = "Output"
            table.cell(1, 1).text = "Prediction"
            after_table = slide.shapes.add_textbox(0, 1_200_000, 4_000_000, 500_000)
            after_table.text = "After the table."
            presentation.save(source)

            with patch.object(pptx_processor, "PROCESSED_DIR", root / "processed"):
                result = pptx_processor.extract_pptx(str(uuid4()), source)

            data = json.loads(Path(result["output_files"]["json"]).read_text(encoding="utf-8"))
            markdown = Path(result["output_files"]["markdown"]).read_text(encoding="utf-8")

        self.assertEqual(data["document_type"], "PPTX")
        self.assertEqual(data["statistics"]["total_pages"], 1)
        self.assertEqual(data["statistics"]["total_tables"], 1)
        self.assertIn("Neural Networks", data["pages"][0]["text"])
        self.assertIn("Prediction", markdown)
        self.assertLess(markdown.index("Prediction"), markdown.index("After the table."))


if __name__ == "__main__":
    unittest.main()
