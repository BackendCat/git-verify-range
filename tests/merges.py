#!/usr/bin/python3 -I
"""Compare replay evidence with small Git object graphs in both formats."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from histories import Fixture, TOOL

OPTION = "--allow-clean-merges"


class Merges(unittest.TestCase):
    algorithm = "sha1"

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(scratch.cleanup)
        self.repo = Fixture(Path(scratch.name), self.algorithm)
        self.base = self.repo.create([], "unsigned", "base")

    def node(self, parents, files, status="allowed"):
        entries = bytearray()
        for name, body in files.items():
            blob = self.repo.write(body, "blob")
            entries.extend(b"100644 blob " + blob.encode() + b"\t" + name + b"\0")
        self.repo.tree = self.repo.git("mktree", "-z", content=bytes(entries))
        return self.repo.create(parents, status, "fixture")

    def check(self, tip, approve=False):
        report = self.repo.check(self.base, tip, OPTION, codes=(int(not approve),))
        gate = self.repo.run(TOOL.with_name("gitrange-static"), self.base + ".." + tip,
                             self.repo.path, self.repo.policy, OPTION, codes=(int(not approve),))
        self.assertEqual(b"APPROVE" in gate.stdout, approve)
        self.assertFalse(report["ssh_approved"])
        row = report["commits"][0]
        self.assertEqual(row["oid"], tip)
        self.assertFalse(row["allowed"])
        return row

    def test_clean(self):
        left = self.node([self.base], {b"a": b"a"})
        right = self.node([self.base], {b"b": b"b"})
        tip = self.node([left, right], {b"a": b"a", b"b": b"b"}, "unsigned")
        self.repo.check(self.base, tip, codes=(1,))
        row = self.check(tip, True)
        self.assertEqual(row["replay"]["status"], "clean")
        self.assertEqual(row["status"], "unsigned")
        self.assertTrue(row["accepted"])

    def test_added_file(self):
        left = self.node([self.base], {b"a": b"a"})
        right = self.node([self.base], {b"b": b"b"})
        tip = self.node([left, right], {b"a": b"a", b"b": b"b", b"bad\n\xff": b"x"}, "unsigned")
        row = self.check(tip)
        self.assertEqual(row["replay"]["files"], ["bad\n\udcff"])
        text = self.repo.run(TOOL, self.base + ".." + tip, "--signers", self.repo.policy,
                             OPTION, codes=(1,)).stdout
        self.assertIn(b"bad\\n\\udcff", text)

    def test_unsigned_side(self):
        left = self.node([self.base], {b"a": b"a"})
        right = self.node([self.base], {b"b": b"b"}, "unsigned")
        tip = self.node([left, right], {b"a": b"a", b"b": b"b"}, "unsigned")
        self.assertTrue(self.check(tip)["accepted"])

    def test_attributes_and_config_do_not_resolve_conflicts(self):
        files = {b".gitattributes": b"x merge=union\n"}
        self.base = self.node([], {**files, b"x": b"old\n"})
        left = self.node([self.base], {**files, b"x": b"left\n"})
        right = self.node([self.base], {**files, b"x": b"right\n"})
        tip = self.node([left, right], {**files, b"x": b"left\nright\n"}, "unsigned")
        self.repo.git("config", "merge.default", "custom")
        self.repo.git("config", "merge.custom.driver", "false")
        (self.repo.path / ".git/info/attributes").write_text("x merge=union\n")
        self.assertEqual(self.check(tip)["replay"]["status"], "conflict")

    def test_conflict_tree_cannot_pass(self):
        self.base = self.node([], {b"x": b"old\n"})
        left = self.node([self.base], {b"x": b"left\n"})
        right = self.node([self.base], {b"x": b"right\n"})
        replay = self.repo.run("git", "merge-tree", "--write-tree", left, right, codes=(1,))
        self.repo.tree = replay.stdout.splitlines()[0].decode()
        tip = self.repo.create([left, right], "unsigned", "record conflict markers")
        result = self.check(tip)["replay"]
        self.assertEqual(result["status"], "conflict")
        self.assertEqual(result["recorded"], result["computed"])
        self.assertEqual(result["files"], [])
        extra = self.node([left, right], {b"x": b"resolved", b"added": b"new"}, "unsigned")
        result = self.check(extra)["replay"]
        self.assertEqual(result["conflicts"], ["x"])
        self.assertEqual(result["files"], ["added", "x"])

    def test_rename_and_edit(self):
        self.base = self.node([], {b"old": b"original"})
        left = self.node([self.base], {b"new": b"original"})
        right = self.node([self.base], {b"old": b"edited"})
        tip = self.node([left, right], {b"new": b"edited"}, "unlisted")
        self.repo.git("config", "merge.renames", "false")
        self.assertEqual(self.check(tip, True)["status"], "unlisted")

    def test_multiple_bases(self):
        left = self.node([self.base], {b"a": b"a"})
        right = self.node([self.base], {b"b": b"b"})
        both = {b"a": b"a", b"b": b"b"}
        a = self.node([left, right], both)
        b = self.node([right, left], both)
        tip = self.node([a, b], both, "unsigned")
        self.assertEqual(self.check(tip)["replay"]["status"], "multiple-bases")

    def test_unrelated_and_octopus(self):
        a = self.node([self.base], {b"a": b"a"})
        b = self.node([], {b"b": b"b"})
        c = self.node([self.base], {b"c": b"c"})
        tip = self.node([a, b], {}, "unsigned")
        self.assertEqual(self.check(tip)["replay"]["status"], "unrelated")
        tip = self.node([a, b, c], {}, "unsigned")
        self.assertEqual(self.check(tip)["replay"]["status"], "need-two-distinct-parents")

    def test_single_parent_hints(self):
        plain = self.node([self.base], {}, "unsigned")
        self.assertIn("squash", self.check(plain)["hint"])
        bot = self.repo.write(self.repo.body(plain).replace(b"author Fixture", b"author renovate[bot]"))
        self.assertIn("bot", self.check(bot)["hint"])


class Wide(Merges):
    algorithm = "sha256"


if __name__ == "__main__":
    unittest.main()
