import pytest

from receipts.sources import SourceError, load_sources, timestamp_at

VTT = (
    "WEBVTT\n\n1\n00:03:12.000 --> 00:03:15.000\nwe were quoted almost\n"
    "double by the other lot\n"
)
SRT = "1\n00:03:12,000 --> 00:03:15,000\nwe were quoted almost\ndouble by the other lot\n"


def test_txt_id_from_stem(tmp_path):
    (tmp_path / "call-07.txt").write_text("we were quoted almost double", encoding="utf-8")
    sources = load_sources(tmp_path)
    assert list(sources) == ["call-07"]
    assert sources["call-07"].text == "we were quoted almost double"


def test_vtt(tmp_path):
    (tmp_path / "call-01.vtt").write_text(VTT, encoding="utf-8")
    src = load_sources(tmp_path / "call-01.vtt")["call-01"]
    assert src.text == "we were quoted almost double by the other lot"
    assert timestamp_at(src, src.text.index("double")) == "00:03:12"


def test_srt(tmp_path):
    (tmp_path / "call-02.srt").write_text(SRT, encoding="utf-8")
    src = load_sources(tmp_path)["call-02"]
    assert src.text == "we were quoted almost double by the other lot"
    assert timestamp_at(src, 0) == "00:03:12"


def test_csv_rows_with_id(tmp_path):
    (tmp_path / "reviews.csv").write_text("id,text\nr1,first review\nr2,second review\n")
    sources = load_sources(tmp_path / "reviews.csv")
    assert sources["r1"].text == "first review"
    assert sources["r2"].text == "second review"


def test_csv_rows_without_id(tmp_path):
    (tmp_path / "reviews.csv").write_text("text\nfirst review\nsecond review\n")
    assert list(load_sources(tmp_path / "reviews.csv")) == ["row-1", "row-2"]


def test_cp1252_csv(tmp_path):
    (tmp_path / "reviews.csv").write_bytes(b"id,text\nr1,caf\xe9 was too slow and expensive\n")
    assert "café" in load_sources(tmp_path / "reviews.csv")["r1"].text


def test_utf8_bom_stripped(tmp_path):
    (tmp_path / "reviews.csv").write_bytes("id,text\nr1,hello there\n".encode("utf-8-sig"))
    src = load_sources(tmp_path / "reviews.csv")
    assert list(src) == ["r1"]
    assert "﻿" not in src["r1"].text


def test_nfc_on_load(tmp_path):
    (tmp_path / "a.txt").write_text("café", encoding="utf-8")
    assert load_sources(tmp_path)["a"].text == "café"


def test_no_timestamp_for_plain_text(tmp_path):
    (tmp_path / "a.txt").write_text("hello", encoding="utf-8")
    assert timestamp_at(load_sources(tmp_path)["a"], 0) is None


def test_unreadable_raises(tmp_path):
    with pytest.raises(SourceError):
        load_sources(tmp_path / "missing.txt")


def test_duplicate_ids_raise(tmp_path):
    (tmp_path / "call-1.txt").write_text("one", encoding="utf-8")
    (tmp_path / "call-1.md").write_text("two", encoding="utf-8")
    with pytest.raises(SourceError, match="duplicate source id"):
        load_sources(tmp_path)


def test_csv_missing_text_column(tmp_path):
    (tmp_path / "r.csv").write_text("id,body\nr1,hello\n")
    with pytest.raises(SourceError, match="text"):
        load_sources(tmp_path / "r.csv")


def test_vtt_voice_tags_and_short_times(tmp_path):
    (tmp_path / "c.vtt").write_text(
        "WEBVTT\n\nNOTE recorded on zoom\n\n03:12.500 --> 03:14.000\n<v Sam>price is the issue</v>\n"
    )
    src = load_sources(tmp_path)["c"]
    assert src.text == "price is the issue"
    assert timestamp_at(src, 0) == "00:03:12"


def test_single_file_must_be_supported_type(tmp_path):
    f = tmp_path / "secrets.env"
    f.write_text("API_TOKEN=abc", encoding="utf-8")
    with pytest.raises(SourceError, match="unsupported"):
        load_sources(f)


def test_vtt_with_cr_only_line_endings(tmp_path):
    (tmp_path / "c.vtt").write_bytes(VTT.replace("\n", "\r").encode())
    assert load_sources(tmp_path)["c"].text == "we were quoted almost double by the other lot"
