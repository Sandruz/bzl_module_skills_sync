# bzl_module_skills_sync

Gateway that makes skills shipped inside `bazel_dep` modules visible to AI agents (Claude Code, OpenCode, Codex, Gemini CLI, ...) with no skill files committed to the consumer repo.

## Consumer

```starlark
bazel_dep(name = "your_module", version = "0.1.0")   # ships skills
bazel_dep(name = "bzl_module_skills_sync", version = "0.1.0", dev_dependency = True)
```

That is all. On the first normal `bazel build` (anything that triggers toolchain resolution: cc, python, java, module rules...), skills are projected as symlinks:

- `.agents/skills/bazel_<name>` (cross-vendor convention)
- `.claude/skills/bazel_<name>` (Claude Code)

Links are hidden via `.git/info/exclude`. Stale links are removed when a dep is dropped. Re-syncs when `MODULE.bazel` / `MODULE.bazel.lock` change.

Override targets: `AGENT_SKILLS_TARGETS=.agents/skills,.cursor/skills`.

### Manual sync / CI gate

```
bazel run @bzl_module_skills_sync//:sync
```

Same script, but explicit: use it to force a refresh, or in CI. Exits non-zero on invalid skills (bad frontmatter, name != dir name, duplicate names).

## Module author

Add `skills/<name>/SKILL.md` with frontmatter `name` (== dir name) and `description`. No dependency on this module needed.

## How the auto-trigger works

`bzl_module_skills_sync` calls `register_toolchains("@agent_skills//:toolchain")` in its own `MODULE.bazel`. Bazel loads registered toolchains during toolchain resolution, which fetches the local repo `@agent_skills`; its repo rule runs `tools/sync_skills.py` against the root workspace.

## Limitations

- Fires only on commands that resolve toolchains. `bazel query` / `bazel fetch` on a fresh clone won't project; run the manual sync.
- Writes into the source tree during fetch (discouraged by Bazel; not suitable for remote execution or read-only workspaces).
- Needs host `python3`; makes a nested `bazel` call (separate output base, `~/.cache/bzl_module_skills_sync/<hash>`) to resolve module repos.
- Only direct deps of the root module are scanned.
- Auto-trigger errors are printed as DEBUG output; use the manual sync to see failures.

## Layout

- `extensions.bzl`: repo rule + extension (auto-trigger)
- `tools/sync_skills.py`: discovery, validation, projection
- `examples/your_module`: module shipping skills; `examples/consumer_app`: consumer

Test: `bazel test //:sync_test`. E2E: `cd examples/consumer_app && bazel build //...`.
