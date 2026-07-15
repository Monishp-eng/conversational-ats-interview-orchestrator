from pathlib import Path
import pytest
from PIL import Image
from resume_ingestion.services.file_validator import FileValidator
from resume_ingestion.config.settings import get_settings

def test_file_validator_image(tmp_path):
    settings = get_settings()
    # Temporarily set max size and cache to default
    validator = FileValidator(settings)
    
    # 1. Create a tiny test image (too small, should fail validation)
    small_img_path = tmp_path / "small.png"
    img = Image.new("RGB", (100, 100), color="white")
    img.save(small_img_path)
    
    with pytest.raises(ValueError, match="Image resolution is too low"):
        validator.validate_file(small_img_path)
        
    # 2. Create a valid sized image
    valid_img_path = tmp_path / "valid.png"
    img = Image.new("RGB", (400, 400), color="white")
    img.save(valid_img_path)
    
    mime = validator.validate_file(valid_img_path)
    assert mime == "image/png"

def test_signature_check(tmp_path):
    settings = get_settings()
    validator = FileValidator(settings)
    
    # Create a spoofed file: PNG extension but starts with PDF bytes (which is allowed)
    spoofed_path = tmp_path / "spoofed.png"
    with open(spoofed_path, "wb") as f:
        f.write(b"%PDF-1.4")
        
    with pytest.raises(ValueError, match="File signature"):
        validator.validate_file(spoofed_path)
