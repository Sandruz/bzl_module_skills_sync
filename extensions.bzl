"""Auto-projects skills from the root module's deps when the repo is loaded."""

def _impl(rctx):
    py = rctx.which("python3") or rctx.which("python")
    root = rctx.workspace_root
    rctx.watch(root.get_child("MODULE.bazel"))
    rctx.watch(root.get_child("MODULE.bazel.lock"))
    if py:
        res = rctx.execute(
            [py, rctx.path(rctx.attr._script)],
            environment = {"BUILD_WORKSPACE_DIRECTORY": str(root)},
            timeout = 600,
        )

        # buildozer: failures must not break the build
        if res.return_code != 0:
            print("bzl_module_skills_sync: sync failed:\n" + res.stderr)  # buildifier: disable=print
        else:
            print(res.stdout.strip())  # buildifier: disable=print
    rctx.file("BUILD.bazel", """
toolchain_type(name = "type")
filegroup(name = "impl")
toolchain(name = "toolchain", toolchain_type = ":type", toolchain = ":impl")
""")

_projector = repository_rule(
    implementation = _impl,
    local = True,
    attrs = {"_script": attr.label(default = "//:tools/sync_skills.py")},
)

def _ext(_mctx):
    _projector(name = "agent_skills")

skill_projection = module_extension(implementation = _ext)
