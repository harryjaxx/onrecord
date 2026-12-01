from hypothesis import given
from hypothesis import strategies as st

from onrecord.match import normalise


def test_basic():
    assert normalise("Hello, World!").text == "hello world"


def test_apostrophes_and_curly_quotes():
    assert normalise("“Don’t” stop").text == normalise('"Don\'t" stop').text == "don t stop"


def test_casefold():
    assert normalise("Straße").text == "strasse"


def test_accents_kept_by_default():
    assert normalise("Café crème").text == "café crème"


def test_fold_accents():
    assert normalise("Café crème", fold_accents=True).text == "cafe creme"


def test_cjk_kept():
    assert normalise("価格が高すぎます。").text == "価格が高すぎます"


def test_index_map():
    n = normalise("Hi,  there")
    assert n.text == "hi there"
    assert n.index[3] == 5
    assert len(n.index) == len(n.text)


@given(st.text())
def test_idempotent(s):
    once = normalise(s).text
    assert normalise(once).text == once


@given(st.text())
def test_index_length_always_matches(s):
    n = normalise(s)
    assert len(n.index) == len(n.text)


def test_punctuation_only_is_empty():
    assert normalise("!!! … 🙂").text == ""


MIXED = st.text(alphabet=st.sampled_from(
    list("abcXYZ019 ,.-+$%_\t\n'\"") + ["é", "́", "’", "£", "−", "٥", "価", "ß", "ﬁ", "‍", "🙂"]
))


@given(MIXED)
def test_fast_path_matches_reference_on_mixed_text(s):
    from onrecord.match import _normalise_reference

    fast, ref = normalise(s), _normalise_reference(s)
    assert fast.text == ref.text
    assert fast.index == ref.index


@given(st.text())
def test_fast_path_matches_reference_on_any_text(s):
    from onrecord.match import _normalise_reference

    assert normalise(s) == _normalise_reference(s)


def test_large_ascii_source_is_fast():
    import time

    big = "the team talked about onboarding and dashboards, $5 and 50% off. " * 30000
    start = time.perf_counter()
    normalise(big + "unique tail one")
    assert time.perf_counter() - start < 2


def test_sign_before_accented_digit_matches_reference():
    from onrecord.match import _normalise_reference

    for s in ("-0́", "price +5́ points", "a-1́"):
        assert normalise(s) == _normalise_reference(s), s
