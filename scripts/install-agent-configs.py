#!/usr/bin/env python3
"""Merge shared agent settings with private fragments and install symlinks."""
import argparse
import datetime
import filecmp
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

try:
    import tomllib
except ImportError:
    sys.exit("Agent config installation requires Python 3.11+. Run ./update-agents.sh to detect it automatically.")

REPO = Path(__file__).resolve().parent.parent


def read(path):
    text = path.read_text()
    data = json.loads(text) if path.suffix == ".json" else tomllib.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a configuration object: {path}")
    return data


def merge(base, override):
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = value
    return result


def difference(current, base):
    """Keep existing values that differ from the shared defaults on migration."""
    result = {}
    for key, value in current.items():
        if key not in base or value != base[key]:
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                value = difference(value, base[key])
            result[key] = value
    return result


def toml_value(value):
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{toml_value(k)} = {toml_value(v)}" for k, v in value.items()) + " }"
    raise ValueError(f"Unsupported TOML value: {type(value).__name__}")


def serialize(data, suffix):
    if suffix == ".json":
        return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    lines = []

    def table(values, path):
        if path:
            lines.append("[" + ".".join(toml_value(k) for k in path) + "]")
        for key, value in values.items():
            if not isinstance(value, dict):
                lines.append(f"{toml_value(key)} = {toml_value(value)}")
        for key, value in values.items():
            if isinstance(value, dict):
                lines.append("")
                table(value, path + [key])

    table(data, [])
    text = "\n".join(lines) + "\n"
    if tomllib.loads(text) != data:
        raise ValueError("TOML serialization failed round-trip validation")
    return text


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def link_codex_instructions(home, repo):
    source = repo / "AGENTS.md"
    target = home / ".codex/AGENTS.md"
    if not source.is_file():
        raise ValueError(f"Missing global Codex instructions: {source}")
    if target.is_symlink() and target.resolve() == source.resolve():
        print(f"Linked {target} -> {source}")
        return
    if target.exists() or target.is_symlink():
        backup = target.with_name(target.name + ".pre-dotfiles")
        if backup.exists() or backup.is_symlink():
            raise ValueError(f"Backup already exists; preserve or move it first: {backup}")
        if target.is_dir():
            raise ValueError(f"Expected an instructions file, found a directory: {target}")
        target.rename(backup)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(source)
    print(f"Linked {target} -> {source}")


def write_antigravity_skills(home, source):
    resolved_source = source.resolve()
    target = home / ".gemini/config/skills.json"
    write(target, serialize({"entries": [{"path": str(resolved_source)}]}, ".json"))
    print(f"Wrote {target} -> {resolved_source}")


def link_skills(home, repo):
    source = repo / "skills"
    if not source.is_dir():
        return
    for skill in sorted(source.iterdir()):
        if not skill.is_dir() or not (skill / "SKILL.md").is_file():
            continue
        for agent in ("claude", "codex"):
            target = home / f".{agent}" / "skills" / skill.name
            if target.is_symlink() and target.resolve() == skill.resolve():
                print(f"Linked {target} -> {skill}")
                continue
            if target.exists() or target.is_symlink():
                print(f"Keeping existing {target}; cannot link {skill}", file=sys.stderr)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(skill, target_is_directory=True)
            print(f"Linked {target} -> {skill}")
    write_antigravity_skills(home, source)


def link_memories(home, repo, user_home):
    """Link each claude-memory/<project> into the Claude project folder for ~/<project>."""
    source = repo / "claude-memory"
    if not source.is_dir():
        return
    for memory in sorted(source.iterdir()):
        if not memory.is_dir():
            continue
        # The folder is named for ~/dev/x as "dev-x", matching how Claude Code encodes a path.
        project = project_key(user_home) + "-" + memory.name
        target = home / ".claude/projects" / project / "memory"
        if target.is_symlink() and target.resolve() == memory.resolve():
            print(f"Linked {target} -> {memory}")
            continue
        if target.is_dir() and not target.is_symlink():
            unsaved = [p.name for p in sorted(target.iterdir())
                       if not (memory / p.name).is_file() or not p.is_file()
                       or not filecmp.cmp(p, memory / p.name, shallow=False)]
            if unsaved:
                print(f"Keeping existing {target}; copy into {memory} first: {', '.join(unsaved)}",
                      file=sys.stderr)
                continue
            shutil.rmtree(target)
        elif target.exists() or target.is_symlink():
            print(f"Keeping existing {target}; cannot link {memory}", file=sys.stderr)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(memory, target_is_directory=True)
        print(f"Linked {target} -> {memory}")


def project_key(path):
    return "".join(c if c.isascii() and c.isalnum() else "-" for c in str(path))


def install(home, repo=REPO, user_home=None):
    root = repo / "agents"
    plans = []
    for name, source, destination in (
        ("claude", "claude-settings.json", ".claude/settings.json"),
        ("codex", "codex-config.toml", ".codex/config.toml"),
    ):
        target = home / destination
        suffix = target.suffix
        fragments = repo / (name + ".d")
        generated = root / (name + "-config" + suffix)
        snapshot = root / (name + ".last-installed" + suffix)
        base = read(repo / source)
        migration = None
        current_codex = None
        if name == "codex" and target.exists():
            try:
                current_codex = read(target)
            except ValueError as error:
                raise ValueError(f"Cannot preserve MCP settings from {target}: {error}") from error
        # After migration, shared defaults and fragments replace non-MCP live edits.
        if not snapshot.exists() and target.exists():
            backup = target.with_name(target.name + ".pre-dotfiles")
            if backup.exists() or backup.is_symlink():
                raise ValueError(f"Backup already exists; preserve or move it first: {backup}")
            migration = difference(read(target), base)
            if name == "codex":
                # Import global preferences only, not per-directory trust decisions.
                migration.pop("projects", None)
            if (fragments / ("00-imported" + suffix)).exists():
                raise ValueError(f"Refusing to overwrite existing imported settings in {fragments}")
        merged = merge(base, migration or {})
        for fragment in sorted(fragments.glob("*" + suffix)):
            merged = merge(merged, read(fragment))
        if current_codex is not None:
            # Preserve CLI additions, edits and removals, including the last server.
            # Replace the whole section so stale fragment values cannot reappear.
            merged.pop("mcp_servers", None)
            if "mcp_servers" in current_codex:
                merged["mcp_servers"] = current_codex["mcp_servers"]
        plans.append((target, fragments, generated, snapshot, migration, serialize(merged, suffix)))

    # Validate both configurations before changing any destination.
    link_codex_instructions(home, repo)
    for target, fragments, generated, snapshot, migration, text in plans:
        fragments.mkdir(parents=True, exist_ok=True)
        if not snapshot.exists() and target.exists():
            backup = target.with_name(target.name + ".pre-dotfiles")
            if backup.exists() or backup.is_symlink():
                raise ValueError(f"Backup already exists; preserve or move it first: {backup}")
            shutil.copy2(target, backup)
            backup.chmod(0o600)
        if migration is not None:
            write(fragments / ("00-imported" + target.suffix), serialize(migration, target.suffix))
        write(generated, text)
        write(snapshot, text)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or target.exists():
            target.unlink()
        target.symlink_to(generated)
        print(f"Linked {target} -> {generated}; local fragments: {fragments}")
    link_skills(home, repo)
    link_memories(home, repo, user_home or Path.home())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", nargs="?", type=Path, default=Path.home(),
        help="directory to install .codex and .claude into (default: your home directory)",
    )
    args = parser.parse_args()
    try:
        install(args.destination.expanduser().resolve())
    except (ValueError, OSError) as error:
        sys.exit(str(error))
