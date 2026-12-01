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
