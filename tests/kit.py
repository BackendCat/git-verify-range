"""A repository of its own for each test, with keys that are made for it."""

import os
import pathlib
import subprocess
import tempfile
import unittest

PROGRAM = pathlib.Path(os.environ["GIT_VERIFY_RANGE"]).resolve()


class Repository:
    def __init__(self, folder, algorithm="sha1"):
        self.path = pathlib.Path(folder) / algorithm
        self.path.mkdir()
        self.signers = self.path / "signers"
        self.env = {"PATH": f"{PROGRAM.parent}:/usr/bin:/bin", "HOME": str(self.path), "LC_ALL": "C",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        for role in "AUTHOR", "COMMITTER":
            self.env |= {f"GIT_{role}_NAME": "Somebody", f"GIT_{role}_EMAIL": "somebody@example.org",
                         f"GIT_{role}_DATE": "1700000000 +0000"}
        for name in "ann", "eve":
            self.run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", self.path / name)
        self.signers.write_text(f'ann@example.org namespaces="git" {self.public("ann")}\n')
        self.git("init", "-q", "-b", "main", f"--object-format={algorithm}")
        self.git("config", "gpg.format", "ssh")
        self.git("config", "gpg.ssh.allowedSignersFile", self.signers)
        self.empty = self.git("mktree", given=b"")

    def public(self, name):
        return " ".join((self.path / f"{name}.pub").read_text().split()[:2])

    def run(self, *call, given=None, status=0):
        ran = subprocess.run([str(word) for word in call], cwd=self.path, env=self.env, input=given, capture_output=True, timeout=60)
        if status is not None and ran.returncode != status:
            raise AssertionError(f"{call} ended with {ran.returncode}, not {status}\n{ran.stdout.decode()}{ran.stderr.decode()}")
        return ran

    def git(self, *call, given=None):
        return self.run("git", *call, given=given).stdout.decode().strip()

    def commit(self, parents, by="ann", message="a change", files=None):
        """by is a key, or None for no signature, or "damaged" for a signature of another text."""
        tree = self.empty if files is None else self.tree(files)
        call = ["commit-tree", tree, *(word for parent in parents for word in ("-p", parent))]
        if by:
            call.append(f"-S{self.path / ('ann' if by == 'damaged' else by)}")
        made = self.git(*call, "-m", message)
        return self.write(self.body(made) + b"more\n") if by == "damaged" else made

    def tree(self, files):
        listing = b"".join(b"100644 blob " + self.write(content, "blob").encode() + b"\t" + name + b"\0" for name, content in files.items())
        return self.git("mktree", "-z", given=listing)

    def body(self, commit):
        return self.run("git", "cat-file", "commit", commit).stdout

    def write(self, body, kind="commit"):
        return self.git("hash-object", "-t", kind, "-w", "--literally", "--stdin", given=body)

    def loose(self, name):
        return self.path / ".git/objects" / name[:2] / name[2:]

    def check(self, base, tip, *options, status=0, says=""):
        ran = self.run(PROGRAM, f"{base}..{tip}", "--signers", self.signers, *options, status=status)
        out = ran.stdout.decode() + ran.stderr.decode()
        if says not in out:
            raise AssertionError(f"no {says!r} in\n{out}")
        if ("APPROVED" in out) != (status == 0):
            raise AssertionError(f"status {status} with\n{out}")
        return out


class Case(unittest.TestCase):
    algorithm = "sha1"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.repo = Repository(self.folder, self.algorithm)
        self.base = self.repo.commit([], None, "the start")
        self.tip = self.repo.commit([self.base])
