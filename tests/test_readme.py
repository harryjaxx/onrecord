import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_demo

README = (ROOT / "README.md").read_text("utf-8")
CLAIM = (
    "In production on a sales-call pipeline at a UK manufacturing company, "
    "the check caught 10 of 59 AI-extracted quotes (17%) as invented."
)


def test_demo_block_matches_real_demo():
    block = README.split("<!-- demo:start -->")[1].split("<!-- demo:end -->")[0]
    assert block == render_demo.headline()


def test_production_claim_exact():
    assert CLAIM in README


def test_limits_stated():
    assert "does not prove" in README


def test_plugin_install_line():
    assert "/plugin install receipts" in README


def test_assets_exist():
    for name in ("header-dark.svg", "header-light.svg", "demo.svg"):
        assert (ROOT / "docs" / "assets" / name).exists()
