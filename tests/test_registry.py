"""The MCP Registry entry, the Glama claim file and every version field must agree."""

import json
import re
from pathlib import Path

from onrecord import __version__

ROOT = Path(__file__).parent.parent
SERVER = json.loads((ROOT / "server.json").read_text("utf-8"))
NAME = "io.github.harryjaxx/onrecord"


def test_server_json_identity():
    assert SERVER["name"] == NAME
    assert len(SERVER["description"]) <= 100
    (package,) = SERVER["packages"]
    assert (package["registryType"], package["identifier"]) == ("pypi", "onrecord")
    assert package["transport"] == {"type": "stdio"}


def test_server_runs_the_mcp_subcommand_with_the_extra():
    (package,) = SERVER["packages"]
    assert package["runtimeHint"] == "uvx"
    assert package["runtimeArguments"] == [{"type": "named", "name": "--with", "value": "mcp~=2.0"}]
    assert package["packageArguments"] == [{"type": "positional", "value": "mcp"}]


def test_every_version_agrees():
    pyproject = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text("utf-8"),
                          re.MULTILINE).group(1)
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text("utf-8"))
    assert {SERVER["version"], SERVER["packages"][0]["version"], plugin["version"],
            pyproject} == {__version__}


def test_readme_carries_the_pypi_ownership_marker():
    readme = (ROOT / "README.md").read_text("utf-8")
    assert re.search(rf"mcp-name: {re.escape(NAME)}(?=\s|<|-->)", readme)


def test_glama_claim_file():
    glama = json.loads((ROOT / "glama.json").read_text("utf-8"))
    assert glama["maintainers"] == ["harryjaxx"]


def test_plain_uv_sync_can_run_the_mcp_server():
    """Glama (and anyone cloning) runs `uv sync` then `uv run onrecord-mcp`: that path must
    install the MCP SDK and use a Python the SDK ships wheels for."""
    pyproject = (ROOT / "pyproject.toml").read_text("utf-8")
    assert re.search(r'^\[dependency-groups\]\nmcp = \["mcp>=2\.0,<3"\]', pyproject, re.MULTILINE)
    assert re.search(r'^\[tool\.uv\]\ndefault-groups = \["mcp"\]', pyproject, re.MULTILINE)
    assert (ROOT / ".python-version").read_text().strip() == "3.12"


def test_release_workflow_creates_a_github_release():
    """Glama's Auto-Release (and the repo's Releases panel) react to GitHub Releases, not tags."""
    import yaml

    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text("utf-8"))
    job = workflow["jobs"]["github-release"]
    assert job["needs"] == "publish"  # only after PyPI has the version
    assert job["permissions"] == {"contents": "write"}
    commands = " ".join(step.get("run", "") for step in job["steps"])
    assert "gh release create" in commands and "--verify-tag" in commands
