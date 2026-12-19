import json
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import Mock, patch

from PIL import Image
from fastapi import HTTPException
from app.services import ocr_processor


class OCRProcessorTests(unittest.TestCase):
    def test_rejects_image_above_pixel_limit_before_converter(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "large.png"
            image_buffer = io.BytesIO()
            Image.new("RGB", (32, 32), color="white").save(image_buffer, format="PNG")
            source.write_bytes(image_buffer.getvalue())

            with patch.object(ocr_processor, "MAX_EXTRACTED_IMAGE_PIXELS", 10):
                with patch.object(ocr_processor, "DocumentConverter") as converter_class:
                    with self.assertRaises(HTTPException) as raised:
                        ocr_processor.extract_image_document(str(uuid4()), source)

        self.assertEqual(raised.exception.status_code, 413)
        converter_class.assert_not_called()

    def test_image_converter_enables_ocr_and_has_timeout(self):
        with patch.object(ocr_processor, "_image_converter", None):
            with patch.object(ocr_processor, "DocumentConverter") as converter_class:
                ocr_processor.get_image_converter()

        format_options = converter_class.call_args.kwargs["format_options"]
        options = next(iter(format_options.values())).pipeline_options
        self.assertTrue(options.do_ocr)
        self.assertEqual(options.document_timeout, 120)

    def test_image_ocr_normalizes_sections_and_writes_outputs(self):
        item = SimpleNamespace(
            text="Recognized lecture text",
            label="Text",
            prov=[],
        )
        document = SimpleNamespace(iterate_items=lambda: [(item, 0)])
        converter = Mock()
        converter.convert.return_value = SimpleNamespace(
            document=document,
            status="success",
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "scan.png"
            image_buffer = io.BytesIO()
            Image.new("RGB", (32, 32), color="white").save(image_buffer, format="PNG")
            source.write_bytes(image_buffer.getvalue())
            with patch.object(ocr_processor, "PROCESSED_DIR", root / "processed"):
                with patch.object(ocr_processor, "_image_converter", converter):
                    result = ocr_processor.extract_image_document(str(uuid4()), source)

            data = json.loads(Path(result["output_files"]["json"]).read_text(encoding="utf-8"))
            markdown = Path(result["output_files"]["markdown"]).read_text(encoding="utf-8")

        self.assertEqual(data["document_type"], "IMAGE")
        self.assertTrue(data["metadata"]["ocr_enabled"])
        self.assertEqual(data["statistics"]["total_characters"], len("Recognized lecture text"))
        self.assertIn("Recognized lecture text", markdown)
        converter.convert.assert_called_once_with(str(source))


if __name__ == "__main__":
    unittest.main()
