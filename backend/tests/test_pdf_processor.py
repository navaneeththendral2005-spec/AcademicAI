import io
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from uuid import uuid4
from unittest.mock import Mock, patch

import pymupdf
from PIL import Image
from fastapi import HTTPException

from app.services import pdf_processor


class PDFProcessorTests(unittest.TestCase):
    def test_extracts_and_deduplicates_reused_images(self):
        image_buffer = io.BytesIO()
        Image.new("RGB", (24, 24), color="red").save(image_buffer, format="PNG")
        image_bytes = image_buffer.getvalue()

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pdf_path = root / "images.pdf"
            document = pymupdf.open()
            for _ in range(2):
                page = document.new_page()
                page.insert_image(pymupdf.Rect(72, 72, 120, 120), stream=image_bytes)
            document.save(pdf_path)
            document.close()

            pages = pdf_processor.extract_page_content(pdf_path, root / "images")
            unique_file_count = len(list((root / "images").iterdir()))
            file_references = [page["images"][0]["file"] for page in pages]
            extraction_statuses = [
                page["images"][0]["extraction_status"] for page in pages
            ]

        self.assertEqual(sum(page["image_count"] for page in pages), 2)
        self.assertEqual(unique_file_count, 1)
        self.assertEqual(file_references[0], file_references[1])
        self.assertTrue(all(status == "extracted" for status in extraction_statuses))
        self.assertTrue(all(page["images"][0]["image_type"] == "small_graphic" for page in pages))

    def test_converter_explicitly_enables_docling_ocr(self):
        with patch.object(pdf_processor, "_converter", None):
            with patch.object(pdf_processor, "DocumentConverter") as converter_class:
                pdf_processor.get_converter()

        format_options = converter_class.call_args.kwargs["format_options"]
        pdf_options = next(iter(format_options.values())).pipeline_options
        self.assertTrue(pdf_options.do_ocr)

    def test_rejects_non_uuid_document_id_before_writing_output(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "sample.pdf"
            pdf_path.touch()
            with patch.object(pdf_processor, "PROCESSED_DIR", Path(temp_dir) / "processed"):
                with self.assertRaisesRegex(ValueError, "must be a UUID"):
                    pdf_processor.extract_pdf("../../outside", pdf_path)

    def test_rejects_pdf_over_page_limit_before_creating_outputs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pdf_path = root / "sample.pdf"
            document = pymupdf.open()
            document.new_page()
            document.save(pdf_path)
            document.close()
            output_root = root / "processed"

            with patch.object(pdf_processor, "PROCESSED_DIR", output_root):
                with patch.object(pdf_processor, "MAX_PDF_PAGES", 0):
                    with self.assertRaises(HTTPException) as raised:
                        pdf_processor.extract_pdf(str(uuid4()), pdf_path)

        self.assertEqual(raised.exception.status_code, 413)
        self.assertFalse(output_root.exists())

    def test_structured_content_keeps_table_rows_and_columns(self):
        class FakeValues:
            def tolist(self):
                return [["Term", "Definition"]]

        class FakeDataFrame:
            columns = ["Term", "Definition"]
            values = FakeValues()

            def fillna(self, _value):
                return self

            def __len__(self):
                return 1

        dataframe = FakeDataFrame()

        table = Mock()
        table.export_to_dataframe.return_value = dataframe
        document = SimpleNamespace(
            iterate_items=lambda: [],
            tables=[table],
        )
        converter = Mock()
        converter.convert.return_value = SimpleNamespace(
            document=document,
            status="success",
        )

        with patch.object(pdf_processor, "get_converter", return_value=converter):
            result = pdf_processor.extract_structured_content(Path("sample.pdf"))

        self.assertEqual(result["total_tables"], 1)
        self.assertEqual(result["tables"][0]["columns"], ["Term", "Definition"])
        self.assertEqual(result["tables"][0]["rows"], [["Term", "Definition"]])

    def test_two_column_text_is_read_down_each_column(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "two-column.pdf"
            document = pymupdf.open()
            page = document.new_page()
            page.insert_text((72, 72), "LEFT TOP")
            page.insert_text((72, 100), "LEFT BOTTOM")
            page.insert_text((320, 72), "RIGHT TOP")
            page.insert_text((320, 100), "RIGHT BOTTOM")
            document.save(pdf_path)
            document.close()

            pages = pdf_processor.extract_page_content(pdf_path)

        text = pages[0]["text"]
        self.assertLess(text.index("LEFT TOP"), text.index("LEFT BOTTOM"))
        self.assertLess(text.index("LEFT BOTTOM"), text.index("RIGHT TOP"))
        self.assertLess(text.index("RIGHT TOP"), text.index("RIGHT BOTTOM"))
        self.assertTrue(all("bbox" in block for block in pages[0]["text_blocks"]))

    def test_page_text_length_matches_normalized_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "sample.pdf"
            document = pymupdf.open()
            page = document.new_page()
            page.insert_text((72, 72), "  Academic content  ")
            document.save(pdf_path)
            document.close()

            pages = pdf_processor.extract_page_content(pdf_path)

        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["text"], "Academic content")
        self.assertEqual(pages[0]["text_length"], len(pages[0]["text"]))

    def test_extract_pdf_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pdf_path = root / "sample.pdf"
            document = pymupdf.open()
            document.new_page().insert_text((72, 72), "Example")
            document.save(pdf_path)
            document.close()
            structured = {
                "sections": [{
                    "element_type": "text",
                    "text": "Example",
                    "level": 0,
                    "page_number": 1,
                }],
                "tables": [],
                "total_sections": 1,
                "total_tables": 0,
                "conversion_status": "success",
            }

            with patch.object(pdf_processor, "PROCESSED_DIR", root / "processed"):
                with patch.object(pdf_processor, "extract_structured_content", return_value=structured):
                    result = pdf_processor.extract_pdf(str(uuid4()), pdf_path)

            json_path = Path(result["output_files"]["json"])
            markdown_path = Path(result["output_files"]["markdown"])
            self.assertTrue(json_path.is_file())
            self.assertTrue(markdown_path.is_file())
            self.assertIn("Example", markdown_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
