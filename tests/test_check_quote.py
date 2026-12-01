from hypothesis import given
from hypothesis import strategies as st

from receipts.match import MatchConfig, check_quote

SRC = (
    "Honestly, we were quoted almost double by the other lot, "
    "so price is way too expensive for us right now."
)


def test_exact_verified():
    r = check_quote("we were quoted almost double", SRC)
    assert r.status == "verified"
    assert SRC[r.spans[0][0] : r.spans[0][1]] == "we were quoted almost double"


def test_case_and_punctuation_variant():
    assert check_quote("WE WERE QUOTED almost double!", SRC).status == "verified"


def test_elision_in_order():
    r = check_quote("we were quoted almost double … price is way too expensive", SRC)
    assert r.status == "verified"
    assert len(r.spans) == 2


def test_out_of_order_rejected():
    r = check_quote("price is way too expensive … we were quoted almost double", SRC)
    assert r.status == "rejected"
    assert r.reason == "spans out of order"


def test_gap_rejected():
    src = (
        "we were quoted almost double by the other lot. "
        + "filler " * 500
        + "price is way too expensive for us."
    )
    r = check_quote("we were quoted almost double … price is way too expensive", src)
    assert r.status == "rejected"
    assert "gap" in r.reason


def test_invented_word_rejected():
    assert check_quote("we were quoted almost exactly double", SRC).status == "rejected"


def test_partial_word_rejected():
    assert check_quote("rice is way too expensive", SRC).status == "rejected"


def test_bracket_only_rejected():
    r = check_quote("[great product overall]", SRC)
    assert r.status == "rejected"
    assert r.reason == "only bracketed text"


def test_short_fragment():
    assert check_quote("yes, definitely", "yes, definitely, we would buy").status == "too_short"


def test_empty_and_punctuation_only():
    for q in ("", "   ", "!!! 🙂"):
        assert check_quote(q, SRC).status == "too_short"


def test_later_occurrence_used():
    src = (
        "we need it to sync calendars. "
        + "blah " * 120
        + "we need it to sync calendars every morning or we churn"
    )
    r = check_quote("we need it to sync calendars … every morning or we churn", src)
    assert r.status == "verified"


def test_accent_fold():
    src = "le café crème était vraiment trop cher pour nous"
    quote = "le cafe creme etait vraiment trop cher"
    assert check_quote(quote, src).status == "rejected"
    assert check_quote(quote, src, MatchConfig(fold_accents=True)).status == "verified"


def test_japanese():
    src = "正直に言うと、価格が本当に高すぎますね。"
    assert check_quote("価格が本当に高すぎます", src).status == "verified"
    assert check_quote("価格が本当に安すぎます", src).status == "rejected"


WORDS = ["price", "team", "sync", "calendar", "slow", "invoice", "demo", "migrate", "trial"]


@st.composite
def source_and_run(draw):
    words = draw(st.lists(st.sampled_from(WORDS), min_size=8, max_size=40))
    k = draw(st.integers(min_value=4, max_value=len(words)))
    i = draw(st.integers(min_value=0, max_value=len(words) - k))
    return words, i, k


@given(source_and_run())
def test_any_long_substring_verifies(case):
    words, i, k = case
    assert check_quote(" ".join(words[i : i + k]), " ".join(words)).status == "verified"


@given(source_and_run())
def test_inserted_novel_word_rejects(case):
    words, i, k = case
    run = words[i : i + k]
    quote = " ".join(run[:2] + ["zebracorn"] + run[2:])
    assert check_quote(quote, " ".join(words)).status == "rejected"


# --- final-review regressions ---------------------------------------------------------


def test_repetitive_source_does_not_explode():
    import time

    src = "yeah " * 2000
    piece = "yeah yeah yeah yeah"
    quote = " … ".join([piece] * 4 + ["we never said this sentence"])
    start = time.perf_counter()
    assert check_quote(quote, src).status == "rejected"
    assert time.perf_counter() - start < 2


def test_verbatim_quote_with_ellipsis_in_source():
    src = "Customer: I mean... it is just too expensive for what it is, honestly."
    assert check_quote("I mean... it is just too expensive for what it is", src).status == "verified"


def test_verbatim_quote_with_dashes_in_source():
    src = "The price — honestly — is way too much for us this year."
    assert check_quote("The price — honestly — is way too much for us", src).status == "verified"


def test_verbatim_quote_with_inaudible_tag_in_source():
    src = "Well I think [inaudible] the price is way too high for us right now."
    quote = "I think [inaudible] the price is way too high for us"
    assert check_quote(quote, src).status == "verified"


def test_currency_symbol_must_match():
    assert check_quote("it costs £50 a month for us", "it costs $50 a month for us").status == "rejected"


def test_percent_must_match():
    assert check_quote("they raised prices by 50% this year", "they raised prices by 50 this year").status == "rejected"


def test_percent_spacing_is_irrelevant():
    assert check_quote("they raised prices by 50% this year", "they raised prices by 50 % this year").status == "verified"


def test_sign_before_digit_must_match():
    assert check_quote("our churn went -5 points last quarter", "our churn went +5 points last quarter").status == "rejected"


def test_hyphen_between_words_still_ignored():
    assert check_quote("self-serve onboarding is really slow", "self serve onboarding is really slow").status == "verified"


def test_long_bracket_padding_rejected():
    quote = "[The onboarding was a nightmare and we nearly cancelled] we were quoted almost double"
    r = check_quote(quote, SRC)
    assert r.status == "rejected"
    assert "bracket" in r.reason


def test_short_bracket_still_allowed():
    assert check_quote("we were quoted [by them] almost double by the other lot", SRC).status == "verified"


def test_span_offsets_keep_trailing_combining_marks():
    src = "we all love the café"
    r = check_quote("we all love the café", src)
    assert r.status == "verified"
    assert src[r.spans[0][0] : r.spans[0][1]] == src
