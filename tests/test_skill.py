from pathlib import Path

import yaml

SKILL = Path(__file__).parent.parent / "skills" / "receipts" / "SKILL.md"


def test_skill_frontmatter_and_body():
    text = SKILL.read_text("utf-8")
    assert text.startswith("---\n")
    front, body = text[4:].split("\n---\n", 1)
    meta = yaml.safe_load(front)
    assert meta["name"] == "receipts"
    assert 0 < len(meta["description"]) <= 1024
    assert "receipts check" in body
    assert "receipts report" in body
