"""Project SKILL.md folders from resolved bazel_dep modules into agent skill dirs.

Run: bazel run @bzl_module_skills_sync//:sync
Convention: <module>/skills/<skill-name>/SKILL.md (YAML frontmatter: name, description).
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PREFIX = "bazel_"
DEFAULT_TARGETS = ".agents/skills,.claude/skills"
TARGET_DIRS = [d.strip() for d in os.environ.get("AGENT_SKILLS_TARGETS", DEFAULT_TARGETS).split(",") if d.strip()]
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def parse_frontmatter(text):
    m = FRONTMATTER.match(text)
    if not m:
        return None
    fields = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip().strip("\"'")
    return fields


def discover(external_dir, repo_mapping):
    """repo_mapping: apparent name -> canonical repo dir name. Returns (skills, errors)."""
    skills, errors, seen = [], [], {}
    for apparent, canonical in sorted(repo_mapping.items()):
        if not apparent or not canonical:
            continue
        skills_root = Path(external_dir) / canonical / "skills"
        if not skills_root.is_dir():
            continue
        for d in sorted(skills_root.iterdir()):
            md = d / "SKILL.md"
            if not md.is_file():
                continue
            fm = parse_frontmatter(md.read_text(encoding="utf-8"))
            where = f"{apparent}/{d.name}"
            if fm is None or not fm.get("name") or not fm.get("description"):
                errors.append(f"{where}: SKILL.md needs frontmatter with name and description")
                continue
            if fm["name"] != d.name:
                errors.append("{}: frontmatter name {!r} != dir name".format(where, fm["name"]))
                continue
            if fm["name"] in seen:
                errors.append("{}: duplicate skill name {!r} (also in {})".format(where, fm["name"], seen[fm["name"]]))
                continue
            seen[fm["name"]] = apparent
            skills.append({
                "module": apparent,
                "name": fm["name"],
                "path": str(d.resolve()),
                "description": fm["description"],
            })
    return skills, errors


def project(workspace, skills):
    wanted = {PREFIX + s["name"]: s["path"] for s in skills}
    for rel in TARGET_DIRS:
        base = Path(workspace) / rel
        base.mkdir(parents=True, exist_ok=True)
        for entry in base.iterdir():
            if entry.name.startswith(PREFIX) and entry.is_symlink() and entry.name not in wanted:
                entry.unlink()
        for name, target in wanted.items():
            link = base / name
            if link.is_symlink() or link.exists():
                if link.is_symlink() and Path(link).readlink() == target:
                    continue
                if not link.is_symlink():
                    print(f"skip {link}: not a symlink", file=sys.stderr)
                    continue
                link.unlink()
            link.symlink_to(target, target_is_directory=True)


def git_exclude(workspace):
    info = Path(workspace) / ".git" / "info"
    if not info.parent.is_dir():
        return
    info.mkdir(exist_ok=True)
    f = info / "exclude"
    existing = f.read_text() if f.exists() else ""
    add = [ln for ln in (f"{d}/{PREFIX}*" for d in TARGET_DIRS) if ln not in existing.splitlines()]
    if add:
        f.write_text(existing + ("" if existing.endswith("\n") or not existing else "\n") + "\n".join(add) + "\n")


def bazel(workspace, output_base, *args):
    # Separate output_base: `bazel run` holds the main server lock, nested calls would deadlock.
    cmd = ["bazel", "--output_base=" + output_base, *args]
    return subprocess.run(cmd, cwd=workspace, check=True, capture_output=True, text=True).stdout


def module_repos(mapping):
    return sorted({c for c in mapping.values() if c.endswith("+") and "++" not in c})


def find_workspace():
    ws = os.environ.get("BUILD_WORKSPACE_DIRECTORY")
    if ws:
        return ws
    d = Path.cwd()
    for p in [d, *d.parents]:
        if (p / "MODULE.bazel").is_file():
            return str(p)
    sys.exit(f"no MODULE.bazel found above {d}")


def main():
    ws = find_workspace()
    cache = os.environ.get("XDG_CACHE_HOME", Path("~/.cache").expanduser())
    ob = str(Path(cache) / "bzl_module_skills_sync" / hashlib.sha256(ws.encode()).hexdigest()[:12])
    Path(ob).parent.mkdir(parents=True, exist_ok=True)
    mapping = {}
    for line in bazel(ws, ob, "mod", "dump_repo_mapping", "").splitlines():
        if line.strip():
            mapping.update(json.loads(line))
    repos = module_repos(mapping)
    if repos:
        bazel(ws, ob, "fetch", *["--repo=@@" + r for r in repos])
    skills, errors = discover(Path(ob) / "external", mapping)
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    project(ws, skills)
    git_exclude(ws)
    for s in skills:
        print("{}  [{}]".format(s["name"], s["module"]))
    print(f"{len(skills)} skill(s) projected")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
