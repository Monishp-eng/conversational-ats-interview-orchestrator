from pydantic import BaseModel
from typing import Optional

class ParseRequest(BaseModel):
    """Optional metadata sent alongside the file upload."""
    request_id: Optional[str] = None
    enable_ocr: bool = True
    enable_llm_fallback: bool = False
