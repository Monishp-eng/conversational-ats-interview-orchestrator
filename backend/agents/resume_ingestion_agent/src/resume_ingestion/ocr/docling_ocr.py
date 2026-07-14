import structlog
from pathlib import Path
from resume_ingestion.ocr.base import BaseOcr, OcrResult

logger = structlog.get_logger()

class DoclingOcr(BaseOcr):
    @property
    def name(self) -> str:
        return "docling_ocr"

    def is_available(self) -> bool:
        try:
            import docling
            return True
        except ImportError:
            return False

    def extract(self, file_path: Path) -> OcrResult:
        warnings = []
        try:
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            
            pipeline_options = PdfPipelineOptions()
            pipeline_options.do_ocr = True
            pipeline_options.force_full_page_ocr = True
            
            converter = DocumentConverter(
                allowed_formats=[InputFormat.PDF],
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
                }
            )
            
            result = converter.convert(file_path)
            doc = result.document
            
            text = doc.export_to_markdown()
            return OcrResult(
                text=text,
                confidence=0.85,
                engine=self.name,
                pages=[text], # Simplified mapping for docling
                warnings=warnings
            )
        except Exception as e:
            logger.error("docling_ocr_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"Docling OCR failed: {str(e)}")
            return OcrResult(text="", engine=self.name, warnings=warnings)
