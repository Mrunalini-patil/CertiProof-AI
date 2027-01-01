import io
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict

from PIL import Image
from pypdf import PdfReader


class OCRAdapter:
    """Extracts text and metadata from uploaded PDF and image certificates.

    Uses pypdf for PDF text extraction, Pillow for image metadata inspection,
    and optional Tesseract OCR when installed on the host machine.
    """

    def status(self) -> Dict[str, Any]:
        has_tesseract = bool(shutil.which("tesseract"))
        return {
            "pdf_parser": "pypdf",
            "image_inspector": "Pillow",
            "tesseract_available": has_tesseract,
            "mode": "ocr_full" if has_tesseract else "pdf_and_metadata_fallback",
        }

    def extract(self, file_bytes: bytes, filename: str, content_type: str) -> Dict[str, Any]:
        text = ""
        metadata: Dict[str, Any] = {}
        method = "metadata_only"

        lower_name = (filename or "").lower()
        if "pdf" in (content_type or "").lower() or lower_name.endswith(".pdf"):
            try:
                reader = PdfReader(io.BytesIO(file_bytes))
                pages_text = [p.extract_text() or "" for p in reader.pages[:5]]
                text = "\n".join(pages_text).strip()
                if reader.metadata:
                    metadata = {
                        "producer": str(reader.metadata.get("/Producer", "")),
                        "creator": str(reader.metadata.get("/Creator", "")),
                        "mod_date": str(reader.metadata.get("/ModDate", "")),
                        "creation_date": str(reader.metadata.get("/CreationDate", "")),
                    }
                method = "pypdf_text"
            except Exception as exc:
                metadata["parse_error"] = str(exc)
        elif (content_type or "").startswith("image/") or lower_name.endswith((".png", ".jpg", ".jpeg", ".webp")):
            try:
                img = Image.open(io.BytesIO(file_bytes))
                metadata = {
                    "format": img.format,
                    "size": f"{img.width}x{img.height}",
                    "mode": img.mode,
                }
                exif = img.getexif()
                if exif:
                    metadata["exif_keys"] = len(exif)
                if shutil.which("tesseract"):
                    with tempfile.NamedTemporaryFile(suffix=".png") as tmp:
                        img.save(tmp.name)
                        out = subprocess.run(
                            ["tesseract", tmp.name, "stdout"],
                            capture_output=True,
                            text=True,
                            timeout=10,
                        )
                        text = out.stdout.strip()
                        method = "tesseract_ocr"
                else:
                    method = "pillow_metadata_no_tesseract"
            except Exception as exc:
                metadata["parse_error"] = str(exc)
        else:
            # Allow plain text demo uploads gracefully
            try:
                text = file_bytes.decode("utf-8", errors="ignore")[:5000]
                method = "plain_text"
            except Exception:
                pass

        parsed_fields = self._parse_fields(text)
        return {
            "method": method,
            "extracted_text": text,
            "metadata": metadata,
            "parsed_fields": parsed_fields,
            "disclaimer": (
                "OCR and document appearance checks cannot prove certificate authenticity. "
                "Issuer confirmation or an authorized verification endpoint is required."
            ),
        }

    def _parse_fields(self, text: str) -> Dict[str, str]:
        fields = {
            "issuer": "",
            "candidate_name": "",
            "certificate_id_code": "",
            "issue_date": "",
            "course_title": "",
        }
        if not text:
            return fields

        patterns = {
            "issuer": r"(?:issuer|issued by|organization)\s*[:\-]\s*([^\n]+)",
            "candidate_name": r"(?:candidate|awarded to|name|presented to)\s*[:\-]\s*([^\n]+)",
            "certificate_id_code": r"(?:certificate\s*id|cert\s*id|credential\s*id|id)\s*[:\-#]\s*([A-Za-z0-9\-_/]+)",
            "issue_date": r"(?:date|issued on|issue date)\s*[:\-]\s*([0-9]{4}-[0-9]{2}-[0-9]{2}|[A-Za-z]+\s+[0-9]{1,2},?\s+[0-9]{4})",
            "course_title": r"(?:course|program|title|skill)\s*[:\-]\s*([^\n]+)",
        }
        for key, pat in patterns.items():
            m = re.search(pat, text, flags=re.IGNORECASE)
            if m:
                fields[key] = m.group(1).strip()[:180]
        return fields


ocr_adapter = OCRAdapter()
