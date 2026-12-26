"""Git supplies replay evidence. No checkout, local configuration or host attributes."""

import os
import subprocess

from .store import CLEAN, GIT, check, object_id


class Replay:
    def __init__(self, store):
        self.view = store.view.parent
        self.width = store.width
        writes = self.view / "replayed"
        writes.mkdir()
        self.env = dict(CLEAN, GIT_OBJECT_DIRECTORY=str(writes),
                        GIT_ALTERNATE_OBJECT_DIRECTORIES=str(store.view), GIT_ATTR_NOSYSTEM="1")
        self.git = [*GIT[:-1], "-c", "core.attributesFile=/dev/null",
                    "-c", "merge.renames=true", "-c", "merge.renameLimit=0",
                    "-c", "merge.directoryRenames=conflict", "-c", "merge.renormalize=false"]
        self.version = self.run("version").stdout.strip().decode("ascii")
        empty = self.run("hash-object", "-w", "-t", "tree", "--stdin")
        self.git.append("--attr-source=" + object_id(empty.stdout.rstrip(b"\n"), self.width))

    def run(self, *args, codes=(0,)):
        run = subprocess.run([*self.git, *args], cwd=self.view, env=self.env,
                             input=b"", capture_output=True, timeout=30)
        check(run.returncode in codes and not run.stderr, f"Git {args[0]} failed or warned")
        return run

    def compare(self, node):
        if len(node.parents) != 2 or node.parents[0] == node.parents[1]:
            return dict(status="need-two-distinct-parents")
        bases = self.run("merge-base", "--all", *node.parents, codes=(0, 1))
        if bases.returncode == 1:
            return dict(status="unrelated")
        candidates = bases.stdout.splitlines()
        if len(candidates) != 1:
            return dict(status="multiple-bases")
        base = object_id(candidates[0], self.width)
        run = self.run("merge-tree", "--write-tree", "--no-messages", "--name-only", "-z",
                       "-Xfind-renames=50%", "-Xno-renormalize", *node.parents, codes=(0, 1))
        parts = run.stdout.split(b"\0")
        check(parts.pop() == b"" and parts, "invalid merge output")
        expected = object_id(parts.pop(0), self.width)
        details = dict(base=base, computed=expected, recorded=node.tree)
        if run.returncode == 1:
            details["conflicts"] = paths(parts)
            status = "conflict"
        else:
            check(not parts, "unexpected merge output")
            if expected == node.tree:
                return dict(status="clean", **details)
            status = "different-tree"

        diff = self.run("diff-tree", "--no-commit-id", "-r", "-z", "--no-renames",
                        "--no-ext-diff", "--no-textconv", "--name-only", expected, node.tree)
        names = diff.stdout.split(b"\0")
        check(names.pop() == b"", "invalid diff output")
        return dict(status=status, files=paths(names), **details)


def paths(names):
    return [os.fsdecode(name) for name in names]
