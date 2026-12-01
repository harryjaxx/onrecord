from receipts.match import closest_passage, verify

SRC = (
    "Honestly, we were quoted almost double by the other lot, "
    "so price is way too expensive for us right now."
)


def test_near_miss_found():
    passage, ratio = closest_passage("we were quoted nearly double by the other lot", SRC)
    assert passage is not None
    assert "almost double" in passage
    assert ratio >= 0.8


def test_unrelated_quote_has_no_close_passage():
    passage, ratio = closest_passage("the dashboard keeps crashing on login", SRC)
    assert passage is None
    assert ratio < 0.6


def test_verify_fills_closest_on_rejection():
    r = verify("we were quoted nearly double by the other lot", SRC)
    assert r.status == "rejected"
    assert r.closest is not None
    assert r.similarity is not None


def test_verify_leaves_verified_alone():
    r = verify("we were quoted almost double", SRC)
    assert r.status == "verified"
    assert r.closest is None


def test_passage_is_original_text():
    passage, _ = closest_passage("we were quoted nearly double by the other lot", SRC)
    assert passage in SRC
