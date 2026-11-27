import tempfile
import unittest
from pathlib import Path

import sync_skills as s


def mk(root, mod, skill, fm):
    d = Path(root) / mod / "skills" / skill
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(fm)


GOOD = "---\nname: %s\ndescription: does x\n---\nbody\n"


class T(unittest.TestCase):
    def test_discover_and_project(self):
        with tempfile.TemporaryDirectory() as t:
            ext = Path(t) / "external"
            mk(ext, "a+", "foo", GOOD % "foo")
            mk(ext, "b+", "bad", "no frontmatter")
            mk(ext, "c+", "foo", GOOD % "foo")
            skills, errors = s.discover(ext, {"a": "a+", "b": "b+", "c": "c+", "": ""})
            self.assertEqual([x["name"] for x in skills], ["foo"])
            self.assertEqual(len(errors), 2)
            ws = Path(t) / "ws"
            ws.mkdir()
            stale = ws / ".claude/skills"
            stale.mkdir(parents=True)
            (stale / "bazel_old").symlink_to(ext)
            s.project(ws, skills)
            self.assertFalse((stale / "bazel_old").exists() or (stale / "bazel_old").is_symlink())
            self.assertTrue((ws / ".agents/skills/bazel_foo/SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
