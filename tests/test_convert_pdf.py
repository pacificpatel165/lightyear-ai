"""
Track H — tests for src/ingestion/convert_pdf.py.

pypdf's PdfReader is mocked throughout - this project already mocks
LLM/network boundaries by default (CLAUDE.md), and PDF parsing is exactly
that kind of external-library boundary: what matters here is that
convert_pdf.py extracts text from every page, cleans it (reusing
loader.py's clean_text(), not reimplementing it), and writes it to the
right place - not whether pypdf's own extraction logic works.
"""

from __future__ import annotations

from unittest.mock import Mock, patch

from src.ingestion import convert_pdf


def _fake_reader(page_texts: list[str | None]) -> Mock:
    pages = []
    for text in page_texts:
        page = Mock()
        page.extract_text.return_value = text
        pages.append(page)
    reader = Mock()
    reader.pages = pages
    return reader


def test_convert_pdf_extracts_cleans_and_writes(tmp_path):
    pdf_path = tmp_path / "mars-facts.pdf"
    pdf_path.write_bytes(b"")  # content irrelevant - PdfReader is mocked
    output_dir = tmp_path / "processed"

    with patch.object(
        convert_pdf, "PdfReader", return_value=_fake_reader(["Mars   is red.\n\n\n", "It has two moons."])
    ):
        output_path = convert_pdf.convert_pdf(pdf_path, output_dir)

    assert output_path == output_dir / "mars-facts.txt"
    assert output_path.read_text(encoding="utf-8") == "Mars is red.\n\nIt has two moons."


def test_convert_pdf_handles_a_page_with_no_extractable_text(tmp_path):
    pdf_path = tmp_path / "scan.pdf"
    pdf_path.write_bytes(b"")
    output_dir = tmp_path / "processed"

    with patch.object(convert_pdf, "PdfReader", return_value=_fake_reader(["Some text.", None])):
        output_path = convert_pdf.convert_pdf(pdf_path, output_dir)

    assert output_path.read_text(encoding="utf-8") == "Some text."


def test_convert_all_processes_every_pdf_in_raw_dir(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "a.pdf").write_bytes(b"")
    (raw_dir / "b.pdf").write_bytes(b"")
    (raw_dir / "not-a-pdf.txt").write_text("ignore me")
    output_dir = tmp_path / "processed"

    with patch.object(convert_pdf, "PdfReader", return_value=_fake_reader(["Content."])):
        outputs = convert_pdf.convert_all(raw_dir, output_dir)

    assert sorted(p.name for p in outputs) == ["a.txt", "b.txt"]


def test_convert_all_returns_empty_list_when_no_pdfs_present(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    outputs = convert_pdf.convert_all(raw_dir, output_dir)

    assert outputs == []
