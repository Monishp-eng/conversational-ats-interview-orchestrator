import structlog
from pathlib import Path
from resume_ingestion.ocr.base import BaseOcr, OcrResult

logger = structlog.get_logger()

class TesseractOcr(BaseOcr):
    def __init__(self, cmd: str = "tesseract", lang: str = "eng", psm: int = 3, dpi: int = 300):
        self.cmd = cmd
        self.lang = lang
        self.psm = psm
        self.dpi = dpi

    @property
    def name(self) -> str:
        return "tesseract"

    def is_available(self) -> bool:
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = self.cmd
            pytesseract.get_tesseract_version()
            return True
        except (ImportError, Exception):
            return False

    def extract(self, file_path: Path) -> OcrResult:
        warnings = []
        pages_text = []
        try:
            import pytesseract
            from pdf2image import convert_from_path
            
            pytesseract.pytesseract.tesseract_cmd = self.cmd
            images = convert_from_path(file_path, dpi=self.dpi)
            
            for i, img in enumerate(images):
                config = f"--psm {self.psm}"
                text = pytesseract.image_to_string(img, lang=self.lang, config=config)
                pages_text.append(text)
                
            return OcrResult(
                text="\n\n".join(pages_text),
                confidence=0.8, # Heuristic confidence
                engine=self.name,
                pages=pages_text,
                warnings=warnings
            )
        except Exception as e:
            logger.error("tesseract_ocr_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"Tesseract OCR failed: {str(e)}")
            return OcrResult(text="", engine=self.name, warnings=warnings)
