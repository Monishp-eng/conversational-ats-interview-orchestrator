"""Unit tests for field_validators."""
import pytest
from resume_ingestion.validation.field_validators import (
    validate_email, validate_phone, validate_url, validate_date_string
)

class TestEmailValidator:
    def test_valid_email(self):
        ok, err = validate_email("john.doe@example.com")
        assert ok is True and err is None

    def test_invalid_email_missing_at(self):
        ok, err = validate_email("johndoeexample.com")
        assert ok is False

    def test_none_email_is_ok(self):
        ok, err = validate_email(None)
        assert ok is True

class TestPhoneValidator:
    def test_none_phone_is_ok(self):
        ok, err = validate_phone(None)
        assert ok is True

    def test_plain_digits(self):
        ok, err = validate_phone("5550123456")
        assert ok is True

class TestUrlValidator:
    def test_valid_https_url(self):
        ok, err = validate_url("https://linkedin.com/in/johndoe")
        assert ok is True

    def test_invalid_url_no_scheme(self):
        ok, err = validate_url("linkedin.com/in/johndoe")
        assert ok is False

    def test_none_url_is_ok(self):
        ok, err = validate_url(None)
        assert ok is True

class TestDateValidator:
    def test_iso_date(self):
        ok, err = validate_date_string("2023-01-15")
        assert ok is True

    def test_year_only(self):
        ok, err = validate_date_string("2019")
        assert ok is True

    def test_present_keyword(self):
        ok, err = validate_date_string("present")
        assert ok is True

    def test_pre_1950_year(self):
        ok, err = validate_date_string("1900")
        assert ok is False

    def test_future_year(self):
        ok, err = validate_date_string("2099")
        assert ok is False

    def test_none_date_is_ok(self):
        ok, err = validate_date_string(None)
        assert ok is True
