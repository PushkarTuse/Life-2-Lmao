"""Tests for the email notification service."""
from __future__ import annotations

import tempfile

from app.services.mailer import build_email_body, load_recipients


class TestLoadRecipients:
    def test_reads_valid_emails(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("# comment line\nuser@example.com\nadmin@test.org\n\n")
            f.flush()
            recipients = load_recipients(f.name)
        assert recipients == ["user@example.com", "admin@test.org"]

    def test_skips_comments_and_blanks(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("# skip\n\n  \n# another\nreal@email.com\n")
            f.flush()
            recipients = load_recipients(f.name)
        assert recipients == ["real@email.com"]

    def test_missing_file_returns_empty(self) -> None:
        recipients = load_recipients("/nonexistent/path/to/recipients.txt")
        assert recipients == []

    def test_skips_lines_without_at_sign(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("not-an-email\nvalid@test.com\n")
            f.flush()
            recipients = load_recipients(f.name)
        assert recipients == ["valid@test.com"]


class TestBuildEmailBody:
    def test_contains_key_metrics(self) -> None:
        body = build_email_body(
            run_id="abc-123",
            total_jobs=50,
            salary_jobs=20,
            top_companies=["Deloitte", "PwC"],
            roles=["ca fresher"],
        )
        assert "abc-123" in body
        assert "50" in body
        assert "20" in body
        assert "Deloitte" in body
        assert "ca fresher" in body

    def test_handles_empty_companies(self) -> None:
        body = build_email_body(
            run_id="test",
            total_jobs=0,
            salary_jobs=0,
            top_companies=[],
            roles=["audit"],
        )
        assert "N/A" in body
