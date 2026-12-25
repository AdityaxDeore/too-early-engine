from __future__ import annotations

import json
import re
from pathlib import Path

PLUGINS = Path(__file__).parents[1]


def test_manifest_is_valid_and_paths_exist() -> None:
    manifest = json.loads((PLUGINS / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert re.fullmatch(r"[a-z0-9-]+", manifest["name"])
    for skill_dir in manifest["skills"]:
        assert (PLUGINS / skill_dir / "SKILL.md").is_file()
    server = manifest["mcpServers"]["too-early-engine"]
    assert "${CLAUDE_PLUGIN_ROOT}/mcp-server" in server["args"]
    assert (PLUGINS / "mcp-server" / "pyproject.toml").is_file()


def test_skill_frontmatter() -> None:
    text = (PLUGINS / "claude-skill" / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---")[1]
    assert re.search(r"^name: too-early-engine$", front, re.M)
    assert re.search(r"^description: .{50,}", front, re.M)
    for tool in ("analyze_idea", "founder_brief", "check_wake_conditions", "trend_metrics"):
        assert f"`{tool}`" in text
