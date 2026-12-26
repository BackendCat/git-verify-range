#!/usr/bin/python3 -I
"""A success marker is necessary but insufficient for a complete snapshot."""

from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from histories import Fixture, TOOL

JUDGE = TOOL.parent / ".cache" / "judge"
GATE = TOOL.with_name("gitrange-static")


class Stream(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.repo = Fixture(self.root, "sha1")
        self.base = self.repo.create([], "unsigned", "base")
        self.mid = self.repo.create([self.base], "allowed", "middle")
        self.tip = self.repo.create([self.mid], "allowed", "tip")
        self.interval = self.base + ".." + self.tip

    def test_interrupted_or_incomplete(self):
        policy = self.repo.policy.read_bytes()
        header = f"GRS3{self.base}\n{self.tip}\n{len(policy)}\n".encode() + policy + b"strict\n"
        blocks = [self.repo.run("git", "cat-file", "--batch", content=oid.encode() + b"\n").stdout
                  for oid in [self.tip, self.mid, self.base, self.repo.tree]]
        body = b"".join(blocks)
        end = b"objects-end\ncomplete\n"
        self.repo.run(JUDGE, content=header + body + end)
        for bad in (body, body + end[:-1], body + end + b"x", body[:-5] + end,
                    body.replace(blocks[1], b"") + end, body.replace(blocks[3], b"") + end,
                    body.replace(b"middle", b"edited") + end, body + blocks[0] + end):
            run = self.repo.run(JUDGE, content=header + bad, codes=(2,))
            self.assertNotIn(b"APPROVE", run.stdout)

    def test_producer_failure(self):
        # Simulate a successful write followed by a failed process exit.
        git = self.root / "late-error"
        git.write_text('#!/bin/bash\n/usr/bin/git "$@" || exit 2\n'
                       'if [[ "$*" == *"cat-file --batch" ]]; then exit 7; fi\n')
        git.chmod(0o700)
        script = self.root / "gate"
        script.write_text(GATE.read_text().replace("/usr/bin/git", str(git)))
        script.chmod(0o700)
        (self.root / ".cache").mkdir()
        shutil.copy2(JUDGE, self.root / ".cache/judge")
        run = self.repo.run(script, self.interval, self.repo.path, self.repo.policy, codes=(2,))
        self.assertIn(b"stream", run.stderr)
        self.assertNotIn(b"APPROVE", run.stdout)

    def test_policy_and_tags(self):
        self.repo.git("tag", "-s", "inner", self.tip, "-m", "inner")
        self.repo.git("tag", "-a", "outer", "inner", "-m", "outer")
        interval = self.base + ".." + self.repo.git("rev-parse", "outer")
        run = self.repo.run(GATE, interval, self.repo.path, self.repo.policy)
        self.assertIn(b"APPROVE 2 commits", run.stdout)
        valid = self.repo.policy.read_bytes()
        for bad in (b"", valid * 2, valid.replace(b"release ", b"release\r"),
                    valid.replace(b'"git"', b'"file"'), valid + b"bad\n"):
            self.repo.policy.write_bytes(bad)
            self.repo.run(GATE, interval, self.repo.path, self.repo.policy, codes=(2,))

    def test_missing_empty_tree(self):
        self.repo.loose(self.repo.tree).rename(self.root / "missing")
        self.repo.run(GATE, self.interval, self.repo.path, self.repo.policy, codes=(2,))


if __name__ == "__main__":
    unittest.main()
