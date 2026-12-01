from receipts.match import MatchConfig, is_unspaced, span_too_short, split_spans


def test_split_on_dots_and_drop_brackets():
    assert split_spans("we were quoted ... almost double [by] the other lot") == [
        "we were quoted",
        "almost double  the other lot",
    ]


def test_split_on_ellipsis_and_spaced_dash():
    assert split_spans("first part … second part — third part") == [
        "first part",
        "second part",
        "third part",
    ]


def test_unspaced_dash_is_not_an_elision():
    assert split_spans("well—actually it was fine") == ["well—actually it was fine"]


def test_bracket_only_gives_no_spans():
    assert split_spans("[inaudible]") == []


def test_is_unspaced():
    assert is_unspaced("価格が高すぎます")
    assert not is_unspaced("price is too high")
    assert not is_unspaced("안녕하세요 반갑습니다")
    assert not is_unspaced("the 価格 is really high")


def test_word_rule():
    assert span_too_short("yes, definitely", MatchConfig())
    assert not span_too_short("this is way too expensive", MatchConfig())


def test_character_rule_for_unspaced_scripts():
    assert span_too_short("価格が高すぎま", MatchConfig())
    assert not span_too_short("価格が本当に高すぎます", MatchConfig())
