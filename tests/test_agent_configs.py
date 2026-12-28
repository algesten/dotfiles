import contextlib
import importlib.util
import io
import json
import shutil
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "configs", Path(__file__).resolve().parents[1] / "scripts/install-agent-configs.py"
)
configs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(configs)


class AgentConfigsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root = self.home / "dev/dotfiles"
        self.root.mkdir(parents=True)
        for source in ("claude-settings.json", "codex-config.toml", "AGENTS.md"):
            shutil.copy2(configs.REPO / source, self.root / source)

    def install(self):
        with contextlib.redirect_stdout(io.StringIO()):
            configs.install(self.home, self.root)

    def test_migration_overrides_and_app_edits(self):
        target = self.home / ".codex/config.toml"
        target.parent.mkdir()
        original = 'model = "local-model"\n[projects."/some/machine/path"]\ntrust_level = "trusted"\n'
        target.write_text(original)
        self.install()
        self.assertTrue(target.is_symlink())
        self.assertEqual(target.resolve(), (self.root / "agents/codex-config.toml").resolve())
        self.assertEqual(
            (self.home / ".claude/settings.json").resolve(),
            (self.root / "agents/claude-config.json").resolve(),
        )
        self.assertFalse((self.home / ".config").exists())
        self.assertEqual(target.with_name("config.toml.pre-dotfiles").read_text(), original)
        self.assertEqual(configs.read(target)["model"], "local-model")
        self.assertNotIn("projects", configs.read(target))
        imported = configs.read(self.root / "codex.d/00-imported.toml")
        self.assertEqual(imported, {"model": "local-model"})
        self.install()
        self.assertNotIn("projects", configs.read(target))
        (self.root / "codex.d/90-local.toml").write_text('[tui]\nshow_tooltips = true\n')
        self.install()
        self.assertTrue(configs.read(target)["tui"]["show_tooltips"])
        self.assertIn("status_line", configs.read(target)["tui"])
        # Simulate an app atomically replacing the symlink.
        text = target.read_text()
        target.unlink()
        target.write_text(text + '\n[app_state]\nchanged = true\n')
        self.install()
        self.assertTrue(target.is_symlink())
        self.assertNotIn("app_state", configs.read(target))
        self.assertTrue(configs.read(target)["tui"]["show_tooltips"])

    def test_codex_mcp_additions_survive_repeated_updates(self):
        self.install()
        target = self.home / ".codex/config.toml"
        servers = {
            "local-server": {
                "command": "npx",
                "args": ["-y", "example-mcp"],
                "env": {"EXAMPLE_TOKEN": "private-test-token"},
            },
            "remote-server": {
                "url": "https://example.com/mcp",
                "bearer_token_env_var": "REMOTE_TOKEN",
                "enabled_tools": ["search", "fetch"],
            },
        }
        current = configs.read(target)
        current["mcp_servers"] = servers
        current["model"] = "temporary-live-edit"
        target.write_text(configs.serialize(current, ".toml"))
        (self.root / "codex.d/90-local.toml").write_text('model = "new-shared-model"\n')

        for _ in range(2):
            self.install()
            self.assertTrue(target.is_symlink())
            self.assertEqual(configs.read(target)["mcp_servers"], servers)
            self.assertEqual(configs.read(target)["model"], "new-shared-model")

    def test_codex_mcp_edits_and_removals_override_imported_and_shared_settings(self):
        target = self.home / ".codex/config.toml"
        target.parent.mkdir()
        original = {
            "mcp_servers": {
                "changed": {"command": "old-command", "env": {"OLD_TOKEN": "old-value"}},
                "removed": {"url": "https://removed.example.com/mcp"},
            },
        }
        target.write_text(configs.serialize(original, ".toml"))
        self.install()
        self.assertEqual(configs.read(self.root / "codex.d/00-imported.toml"), original)
        # Both shared defaults and fragments must yield to the live MCP section.
        with (self.root / "codex-config.toml").open("a") as stream:
            stream.write('\n[mcp_servers.removed]\nurl = "https://removed.example.com/mcp"\n')
        (self.root / "codex.d/90-local.toml").write_text(configs.serialize(original, ".toml"))
        current = configs.read(target)
        current["mcp_servers"] = {"changed": {"url": "https://changed.example.com/mcp"}}
        # Simulate the CLI atomically replacing the managed symlink.
        configs.write(target, configs.serialize(current, ".toml"))
        self.assertFalse(target.is_symlink())

        for _ in range(2):
            self.install()
            self.assertTrue(target.is_symlink())
            self.assertEqual(configs.read(target)["mcp_servers"], current["mcp_servers"])

        # Removing the final server may remove the entire section.
        del current["mcp_servers"]
        target.write_text(configs.serialize(current, ".toml"))
        for _ in range(2):
            self.install()
            self.assertNotIn("mcp_servers", configs.read(target))

    def test_invalid_live_codex_config_does_not_touch_destinations(self):
        self.install()
        target = self.home / ".codex/config.toml"
        target.write_text('broken = [')
        snapshot = self.root / "agents/codex.last-installed.toml"
        original_snapshot = snapshot.read_text()
        claude_target = self.home / ".claude/settings.json"
        original_claude = claude_target.read_text()
        # Claude's pending changes must not be installed before Codex is validated.
        (self.root / "claude.d/90-local.json").write_text('{"effortLevel": "high"}\n')

        with self.assertRaisesRegex(ValueError, "Cannot preserve MCP settings from"):
            self.install()
        self.assertTrue(target.is_symlink())
        self.assertEqual(target.read_text(), 'broken = [')
        self.assertEqual(snapshot.read_text(), original_snapshot)
        self.assertEqual(claude_target.read_text(), original_claude)

    def test_invalid_fragment_does_not_touch_destinations(self):
        fragments = self.root / "codex.d"
        fragments.mkdir(parents=True)
        (fragments / "bad.toml").write_text('broken = [')
        with self.assertRaises(ValueError):
            self.install()
        self.assertFalse((self.home / ".claude/settings.json").exists())
        self.assertFalse((self.home / ".codex/AGENTS.md").exists())

    def test_installs_global_instructions_and_preserves_existing_file(self):
        target = self.home / ".codex/AGENTS.md"
        target.parent.mkdir()
        original = "# Existing instructions\nKeep my preferences.\n"
        target.write_text(original)

        self.install()
        backup = target.with_name("AGENTS.md.pre-dotfiles")
        self.assertTrue(target.is_symlink())
        self.assertEqual(target.resolve(), (self.root / "AGENTS.md").resolve())
        self.assertEqual(backup.read_text(), original)

        self.install()
        self.assertEqual(backup.read_text(), original)
        self.assertTrue(target.is_symlink())

    def test_instruction_backup_conflict_does_not_touch_destinations(self):
        target = self.home / ".codex/AGENTS.md"
        target.parent.mkdir()
        target.write_text("Current preferences\n")
        backup = target.with_name("AGENTS.md.pre-dotfiles")
        backup.write_text("Original preferences\n")

        with self.assertRaisesRegex(ValueError, "Backup already exists"):
            self.install()
        self.assertEqual(target.read_text(), "Current preferences\n")
        self.assertEqual(backup.read_text(), "Original preferences\n")
        self.assertFalse((self.home / ".claude/settings.json").exists())
        self.assertFalse((self.root / "agents").exists())

    def test_fragment_order_and_array_replacement(self):
        self.install()
        fragments = self.root / "claude.d"
        (fragments / "10-local.json").write_text(json.dumps({"permissions": {"allow": ["first"]}}))
        (fragments / "90-local.json").write_text(json.dumps({"permissions": {"allow": ["last"]}}))
        self.install()
        permissions = configs.read(self.home / ".claude/settings.json")["permissions"]
        self.assertEqual(permissions["allow"], ["last"])
        self.assertEqual(permissions["defaultMode"], "auto")

    def test_links_skills_to_all_agents_without_replacing_existing_entries(self):
        skills = self.root / "skills"
        for name in ("amail", "review-cycle"):
            skill = skills / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(f"# {name}\n")
        (skills / "not-a-skill").mkdir()
        existing = self.home / ".claude/skills/amail"
        existing.mkdir(parents=True)
        (existing / "note").write_text("keep")

        skills_json = self.home / ".gemini/config/skills.json"
        self.install()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            configs.install(self.home, self.root)
        self.assertIn(
            f"Linked {self.home / '.codex/skills/amail'} -> {skills / 'amail'}",
            output.getvalue(),
        )
        self.assertIn(
            f"Wrote {skills_json} -> {skills.resolve()}",
            output.getvalue(),
        )

        self.assertEqual((existing / "note").read_text(), "keep")
        self.assertEqual(
            (self.home / ".codex/skills/amail").resolve(), (skills / "amail").resolve()
        )
        for agent in ("claude", "codex"):
            target = self.home / f".{agent}/skills/review-cycle"
            self.assertTrue(target.is_symlink())
            self.assertEqual(target.resolve(), (skills / "review-cycle").resolve())
            self.assertFalse((self.home / f".{agent}/skills/not-a-skill").exists())

        self.assertEqual(
            configs.read(skills_json),
            {"entries": [{"path": str(skills.resolve())}]},
        )

    def test_links_memories_replacing_only_identical_copies(self):
        memories = self.root / "claude-memory"
        for name in ("dev-new", "dev-same", "dev-local"):
            (memories / name).mkdir(parents=True)
            (memories / name / "MEMORY.md").write_text(f"- {name}\n")
        projects = self.home / ".claude/projects"
        key = configs.project_key(self.home)
        same = projects / f"{key}-dev-same/memory"
        same.mkdir(parents=True)
        (same / "MEMORY.md").write_text("- dev-same\n")
        local = projects / f"{key}-dev-local/memory"
        local.mkdir(parents=True)
        (local / "MEMORY.md").write_text("- dev-local\n")
        (local / "unsaved.md").write_text("keep")

        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()) as errors:
                configs.install(self.home, self.root, self.home)
            for name in ("dev-new", "dev-same"):
                target = projects / f"{key}-{name}/memory"
                self.assertTrue(target.is_symlink())
                self.assertEqual(target.resolve(), (memories / name).resolve())
            self.assertFalse(local.is_symlink())
            self.assertEqual((local / "unsaved.md").read_text(), "keep")
            self.assertIn("unsaved.md", errors.getvalue())

    def test_project_key_matches_claude_code_folder_names(self):
        self.assertEqual(configs.project_key("/Users/martin/dev/dotfiles"), "-Users-martin-dev-dotfiles")
        self.assertEqual(configs.project_key("/home/m/dev/cosmic-5k"), "-home-m-dev-cosmic-5k")


if __name__ == "__main__":
    unittest.main()
