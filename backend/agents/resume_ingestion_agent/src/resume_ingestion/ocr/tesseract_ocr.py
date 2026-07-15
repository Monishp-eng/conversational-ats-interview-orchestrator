import structlog
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance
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

    def _preprocess(self, img: Image.Image) -> Image.Image:
        """Preprocess image using Pillow to optimize contrast and sharpness for OCR."""
        try:
            # Grayscale
            img = img.convert('L')
            # Autocontrast
            img = ImageOps.autocontrast(img)
            # Sharpening
            sharpness = ImageEnhance.Sharpness(img)
            img = sharpness.enhance(2.0)
            # Contrast Enhancement
            contrast = ImageEnhance.Contrast(img)
            img = contrast.enhance(1.5)
            return img
        except Exception as e:
            logger.warning("ocr_preprocessing_failed", error=str(e))
            return img

    def extract(self, file_path: Path) -> OcrResult:
        warnings = []
        pages_text = []
        word_confidences = []
        
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = self.cmd
            
            ext = file_path.suffix.lower()
            if ext in [".jpg", ".jpeg", ".png"]:
                logger.info("loading_image_directly_for_ocr", file=str(file_path))
                img = Image.open(file_path)
                images = [img]
            else:
                from pdf2image import convert_from_path
                images = convert_from_path(file_path, dpi=self.dpi)
            
            for i, img in enumerate(images):
                processed_img = self._preprocess(img)
                config = f"--psm {self.psm}"
                
                # Run OCR to get text
                text = pytesseract.image_to_string(processed_img, lang=self.lang, config=config)
                pages_text.append(text)
                
                # Estimate OCR Confidence and word-level confidences
                try:
                    data = pytesseract.image_to_data(processed_img, lang=self.lang, config=config, output_type=pytesseract.Output.DICT)
                    for idx, conf_val in enumerate(data.get('conf', [])):
                        word = data.get('text', [])[idx]
                        # Tesseract returns -1 for blocks/lines/paragraphs, filter these out
                        if conf_val != -1 and str(conf_val).strip() != "" and word.strip():
                            word_confidences.append(float(conf_val))
                except Exception as e:
                    logger.warning("ocr_confidence_calculation_failed", page=i, error=str(e))
            
            # Calculations
            if word_confidences:
                avg_word_conf = (sum(word_confidences) / len(word_confidences)) / 100.0
            else:
                avg_word_conf = 0.8  # fallback default
                
            overall_conf = avg_word_conf
            extraction_conf = avg_word_conf
            
            if overall_conf < 0.6:
                warnings.append(f"Low OCR confidence ({overall_conf:.2f}). Text extraction might be inaccurate.")
                
            return OcrResult(
                text="\n\n".join(pages_text),
                confidence=overall_conf,
                average_word_confidence=avg_word_conf,
                extraction_confidence=extraction_conf,
                engine=self.name,
                pages=pages_text,
                warnings=warnings
            )
        except Exception as e:
            logger.error("tesseract_ocr_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"Tesseract OCR failed: {str(e)}")
            return OcrResult(
                text="",
                confidence=0.0,
                average_word_confidence=0.0,
                extraction_confidence=0.0,
                engine=self.name,
                warnings=warnings
            )
