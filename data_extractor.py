import json
import re
from PyPDF2 import PdfReader
from PIL import Image
import pytesseract
import os

# Common Tesseract install paths on Windows
_TESS_PATHS = [
    r'C:\Program Files\Tesseract-OCR\tesseract.exe',
    r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
]
for _p in _TESS_PATHS:
    if os.path.exists(_p):
        pytesseract.pytesseract.tesseract_cmd = _p
        break


class DataExtractor:
    def extract(self, file_path, file_type):
        if file_type == 'pdf':
            return self._extract_pdf(file_path)
        if file_type in ('png', 'jpg', 'jpeg'):
            return self._extract_image(file_path)
        if file_type == 'json':
            return self._extract_json(file_path)
        return {}

    # ── PDF ───────────────────────────────────────────────────────────────────
    def _extract_pdf(self, file_path):
        reader = PdfReader(file_path)
        text = ''.join(page.extract_text() or '' for page in reader.pages)
        # If PDF has no embedded text, render as image and OCR
        if not text.strip():
            return self._ocr_pdf_as_image(file_path)
        return self._parse_text(text)

    def _ocr_pdf_as_image(self, file_path):
        """Fallback: convert first PDF page to image then OCR."""
        try:
            from pdf2image import convert_from_path
            pages = convert_from_path(file_path, dpi=200)
            text = ''.join(pytesseract.image_to_string(p) for p in pages)
            return self._parse_text(text)
        except Exception:
            return {}

    # ── Image OCR ─────────────────────────────────────────────────────────────
    def _extract_image(self, file_path):
        try:
            img = Image.open(file_path)
            # Pre-process: convert to greyscale for better OCR accuracy
            img = img.convert('L')
            # Upscale small images
            w, h = img.size
            if w < 1000:
                scale = 1000 / w
                img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            config = '--oem 3 --psm 6'
            text = pytesseract.image_to_string(img, config=config)
            parsed = self._parse_text(text)
            if not parsed:
                # Try with original colour image as fallback
                text2 = pytesseract.image_to_string(Image.open(file_path), config=config)
                parsed = self._parse_text(text2)
            return parsed
        except Exception as e:
            return {'_ocr_error': str(e)}

    # ── JSON ──────────────────────────────────────────────────────────────────
    def _extract_json(self, file_path):
        with open(file_path, 'r') as f:
            return json.load(f)

    # ── Text parser ───────────────────────────────────────────────────────────
    def _parse_text(self, text):
        data = {}
        patterns = {
            'hemoglobin':      r'h[ae]moglobin[:\s]+(\d+\.?\d*)',
            'glucose':         r'glucose[:\s]+(\d+\.?\d*)',
            'cholesterol_total': r'(?:total\s+)?cholesterol[:\s]+(\d+\.?\d*)',
            'ldl':             r'ldl[:\s]+(\d+\.?\d*)',
            'hdl':             r'hdl[:\s]+(\d+\.?\d*)',
            'triglycerides':   r'triglycerides?[:\s]+(\d+\.?\d*)',
            'creatinine':      r'creatinine[:\s]+(\d+\.?\d*)',
            'wbc':             r'wbc[:\s]+(\d+\.?\d*)',
            'platelets':       r'platelets?[:\s]+(\d+\.?\d*)',
        }
        for key, pattern in patterns.items():
            match = re.search(pattern, text.lower())
            if match:
                data[key] = float(match.group(1))
        return data
