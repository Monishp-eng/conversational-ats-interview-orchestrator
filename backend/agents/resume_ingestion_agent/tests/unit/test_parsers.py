import pytest
import pymupdf
import docx
from pathlib import Path
from tempfile import NamedTemporaryFile

from resume_ingestion.parsers.pymupdf_parser import PyMuPdfParser
from resume_ingestion.parsers.txt_parser import TxtParser
from resume_ingestion.parsers.docx_parser import DocxParser


@pytest.fixture
def sample_pdf_path(tmp_path):
    pdf_file = tmp_path / "sample_resume.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "John Doe\nSoftware Engineer with 5 years experience in Python and FastAPI.")
    doc.save(pdf_file)
    doc.close()
    return pdf_file


@pytest.fixture
def empty_pdf_path(tmp_path):
    pdf_file = tmp_path / "empty_resume.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(pdf_file)
    doc.close()
    return pdf_file


@pytest.fixture
def sample_txt_path(tmp_path):
    txt_file = tmp_path / "sample_resume.txt"
    txt_file.write_text("Jane Doe\nSenior Backend Developer with Go and Kubernetes skills.", encoding="utf-8")
    return txt_file


@pytest.fixture
def empty_txt_path(tmp_path):
    txt_file = tmp_path / "empty_resume.txt"
    txt_file.write_text("", encoding="utf-8")
    return txt_file


@pytest.fixture
def sample_docx_path(tmp_path):
    docx_file = tmp_path / "sample_resume.docx"
    doc = docx.Document()
    doc.add_paragraph("Alice Smith")
    doc.add_paragraph("Data Scientist with Python and PyTorch expertise.")
    doc.save(docx_file)
    return docx_file


class TestPyMuPdfParser:
    def test_parse_valid_pdf(self, sample_pdf_path):
        parser = PyMuPdfParser()
        result = parser.parse(sample_pdf_path, "application/pdf")
        assert result.parser_name == "pymupdf"
        assert result.page_count >= 1
        assert "John Doe" in result.text
        assert result.confidence > 0.0

    def test_parse_nonexistent_file(self, tmp_path):
        parser = PyMuPdfParser()
        non_existent = tmp_path / "nonexistent.pdf"
        result = parser.parse(non_existent, "application/pdf")
        assert result.confidence == 0.0
        assert len(result.warnings) > 0

    def test_parse_empty_pdf(self, empty_pdf_path):
        parser = PyMuPdfParser()
        result = parser.parse(empty_pdf_path, "application/pdf")
        assert result.confidence == 0.0
        assert any("below threshold" in w or "no text" in w for w in result.warnings)


class TestTxtParser:
    def test_parse_utf8_txt(self, sample_txt_path):
        parser = TxtParser()
        result = parser.parse(sample_txt_path, "text/plain")
        assert result.parser_name == "txt"
        assert "Jane Doe" in result.text
        assert result.confidence >= 0.9

    def test_parse_empty_txt(self, empty_txt_path):
        parser = TxtParser()
        result = parser.parse(empty_txt_path, "text/plain")
        assert result.parser_name == "txt"
        assert result.text.strip() == ""


class TestDocxParser:
    def test_parse_valid_docx(self, sample_docx_path):
        parser = DocxParser()
        if parser.is_available():
            result = parser.parse(sample_docx_path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            assert result.parser_name == "docx"
            assert "Alice Smith" in result.text
            assert result.confidence >= 0.9
