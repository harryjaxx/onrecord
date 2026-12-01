from hypothesis import given
from hypothesis import strategies as st

from receipts.match import normalise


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
