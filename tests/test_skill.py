from pathlib import Path

import yaml

SKILL = Path(__file__).parent.parent / "skills" / "onrecord" / "SKILL.md"


def test_skill_frontmatter_and_body():
    text = SKILL.read_text("utf-8")
    assert text.startswith("---\n")
    front, body = text[4:].split("\n---\n", 1)
    meta = yaml.safe_load(front)
    assert meta["name"] == "onrecord"
    assert 0 < len(meta["description"]) <= 1024
    assert "onrecord check" in body
    assert "onrecord report" in body
