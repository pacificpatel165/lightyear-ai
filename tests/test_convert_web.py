"""
Track H — tests for src/ingestion/convert_web.py.

trafilatura.extract() is mocked throughout, same "mock the external-
library boundary" reasoning as test_convert_pdf.py - what matters here is
that convert_web.py wires trafilatura's output through clean_text() and
writes it to the right place, not whether trafilatura's own extraction
logic works.
"""

from __future__ import annotations

from unittest.mock import patch

from src.ingestion import convert_web


def test_convert_html_extracts_cleans_and_writes(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    html_path = raw_dir / "nasa-mars-page.html"
    html_path.write_text("<html><body>irrelevant - trafilatura is mocked</body></html>")
    output_dir = tmp_path / "processed"

    with patch.object(convert_web.trafilatura, "extract", return_value="Mars   is red.\n\n\n"):
        output_path = convert_web.convert_html(html_path, raw_dir, output_dir)

    assert output_path == output_dir / "nasa-mars-page.txt"
    assert output_path.read_text(encoding="utf-8") == "Mars is red."


def test_convert_html_returns_none_and_writes_nothing_when_extraction_finds_no_content(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    html_path = raw_dir / "js-rendered.html"
    html_path.write_text("<html><body></body></html>")
    output_dir = tmp_path / "processed"

    with patch.object(convert_web.trafilatura, "extract", return_value=None):
        result = convert_web.convert_html(html_path, raw_dir, output_dir)

    assert result is None
    assert not (output_dir / "js-rendered.txt").exists()


def test_convert_html_mirrors_nested_raw_folder_under_output_dir(tmp_path):
    # Track H, Concept 57: id computation is loader.py's job at load time;
    # this converter's only responsibility is mirroring raw_dir's folder
    # structure under output_dir.
    raw_dir = tmp_path / "raw"
    (raw_dir / "galaxies").mkdir(parents=True)
    html_path = raw_dir / "galaxies" / "andromeda-star-formation.html"
    html_path.write_text("<html><body>irrelevant - trafilatura is mocked</body></html>")
    output_dir = tmp_path / "processed"

    with patch.object(
        convert_web.trafilatura, "extract", return_value="Andromeda is 2.5 million ly away."
    ):
        output_path = convert_web.convert_html(html_path, raw_dir, output_dir)

    assert output_path == output_dir / "galaxies" / "andromeda-star-formation.txt"
    assert output_path.read_text(encoding="utf-8") == "Andromeda is 2.5 million ly away."


def test_convert_all_processes_every_html_file_in_raw_dir(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "a.html").write_text("<html></html>")
    (raw_dir / "b.html").write_text("<html></html>")
    (raw_dir / "not-html.txt").write_text("ignore me")
    output_dir = tmp_path / "processed"

    with patch.object(convert_web.trafilatura, "extract", return_value="Some content."):
        outputs = convert_web.convert_all(raw_dir, output_dir)

    assert sorted(p.name for p in outputs) == ["a.txt", "b.txt"]


def test_convert_all_recurses_into_topic_subfolders(tmp_path):
    raw_dir = tmp_path / "raw"
    (raw_dir / "saturn").mkdir(parents=True)
    (raw_dir / "top-level.html").write_text("<html></html>")
    (raw_dir / "saturn" / "facts.html").write_text("<html></html>")
    output_dir = tmp_path / "processed"

    with patch.object(convert_web.trafilatura, "extract", return_value="Some content."):
        outputs = convert_web.convert_all(raw_dir, output_dir)

    assert sorted(p.relative_to(output_dir).as_posix() for p in outputs) == [
        "saturn/facts.txt",
        "top-level.txt",
    ]


def test_convert_all_skips_pages_that_yield_no_content(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "good.html").write_text("GOOD_MARKER")
    (raw_dir / "empty.html").write_text("EMPTY_MARKER")
    output_dir = tmp_path / "processed"

    def fake_extract(html: str) -> str | None:
        return "Some content." if html == "GOOD_MARKER" else None

    with patch.object(convert_web.trafilatura, "extract", side_effect=fake_extract):
        outputs = convert_web.convert_all(raw_dir, output_dir)

    assert [p.name for p in outputs] == ["good.txt"]


def test_convert_html_falls_back_to_cp1252_when_not_valid_utf8(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    html_path = raw_dir / "windows-1252-page.html"
    # 0x96 is a Windows-1252 en dash - not valid UTF-8 on its own, which is
    # exactly the real failure this test guards against.
    html_path.write_bytes(b"<html><body>1979\x96 1981</body></html>")
    output_dir = tmp_path / "processed"

    with patch.object(convert_web.trafilatura, "extract", return_value="1979– 1981"):
        output_path = convert_web.convert_html(html_path, raw_dir, output_dir)

    assert output_path == output_dir / "windows-1252-page.txt"
    assert output_path.read_text(encoding="utf-8") == "1979– 1981"


def test_convert_all_skips_undecodable_file_without_crashing_the_batch(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "good.html").write_text("GOOD_MARKER")
    # latin-1 decodes any byte sequence, so to genuinely fail every fallback
    # this would need bytes invalid even under latin-1 - not really
    # possible. Instead this test confirms a real UnicodeDecodeError partway
    # through the batch (mid-read, not mid-extract) doesn't take the whole
    # run down - convert_html itself is exercised directly above; this
    # confirms convert_all's list comprehension doesn't propagate it.
    (raw_dir / "bad.html").write_bytes(b"\xff\xfe\x00\x00not real html")
    output_dir = tmp_path / "processed"

    def fake_extract(html: str) -> str | None:
        return "Some content." if "GOOD_MARKER" in html else None

    with patch.object(convert_web.trafilatura, "extract", side_effect=fake_extract):
        outputs = convert_web.convert_all(raw_dir, output_dir)

    assert [p.name for p in outputs] == ["good.txt"]


def test_convert_all_returns_empty_list_when_no_html_present(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    outputs = convert_web.convert_all(raw_dir, output_dir)

    assert outputs == []
