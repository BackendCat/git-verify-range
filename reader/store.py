"""Supply hash-checked commit and tag bodies from a stable local object store."""

from contextlib import contextmanager
from hashlib import new
from pathlib import Path
import os
import re
import stat
import subprocess
import tempfile

MAX_BODY = 8 << 20
MAX_TOTAL = 512 << 20
MAX_NODES = 250_000
MAX_EDGES = 1_000_000
MAX_PACKS = 4096
CLEAN = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
         "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_NO_LAZY_FETCH": "1",
         "GIT_NO_REPLACE_OBJECTS": "1", "GIT_ALLOW_PROTOCOL": ""}


class Incomplete(Exception):
    pass


def check(test, reason):
    if not test:
        raise Incomplete(reason)


def object_id(raw, width):
    check(len(raw) == width and re.fullmatch(b"[a-f0-9]+", raw) and raw.strip(b"0"),
          "expected a full nonzero lowercase object ID")
    return raw.decode("ascii")


def directory(path):
    check(stat.S_ISDIR(path.lstat().st_mode), "unsafe repository directory")
    return path


def regular(path):
    check(stat.S_ISREG(path.lstat().st_mode), "expected a regular file")
    return path


def git_directory(root):
    home = directory(Path(root).absolute())
    dot = home / ".git"
    return directory(dot) if os.path.lexists(dot) else home


@contextmanager
def open_store(home, width):
    # Nothing below the supplied git directory becomes Git's working directory.
    source = directory(home / "objects")
    with tempfile.TemporaryDirectory(prefix="gitrange-", dir="/tmp") as name:
        view = Path(name)
        (view / "refs").mkdir()
        (view / "HEAD").write_bytes(b"ref: refs/heads/unused\n")
        if width == 64:
            (view / "config").write_bytes(
                b"[core]\nrepositoryformatversion=1\n[extensions]\nobjectformat=sha256\n")
        packs = view / "objects" / "pack"
        packs.mkdir(parents=True)
        expose_packs(source / "pack", packs, width)
        command = ["/usr/bin/git", "--git-dir=.", "--no-replace-objects",
                   "--no-lazy-fetch", "cat-file", "--batch"]
        with subprocess.Popen(command, cwd=view, env=CLEAN, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as git:
            try:
                yield Store(source, view / "objects", width, git)
                git.stdin.close()
                check(git.wait(timeout=10) == 0, "object reader failed")
            finally:
                if git.poll() is None:
                    git.kill()


def expose_packs(source, target, width):
    if not os.path.lexists(source):
        return
    pattern = re.compile(r"pack-[0-9a-f]{%d}\.idx" % width)
    count = 0
    for index in directory(source).iterdir():
        if pattern.fullmatch(index.name):
            count += 1
            check(count <= MAX_PACKS, "pack limit")
            for path in (index, index.with_suffix(".pack")):
                (target / path.name).symlink_to(regular(path))


class Store:
    def __init__(self, source, view, width, git):
        self.source = source
        self.view = view
        self.width = width
        self.algorithm = "sha1" if width == 40 else "sha256"
        self.git = git
        self.total = 0

    def read(self, oid):
        # Expose matching loose files as needed. No alternates or commit graph.
        prefix = self.source / oid[:2]
        if os.path.lexists(prefix):
            loose = directory(prefix) / oid[2:]
            if os.path.lexists(loose):
                output = self.view / oid[:2]
                output.mkdir(exist_ok=True)
                (output / oid[2:]).symlink_to(regular(loose))

        self.git.stdin.write(oid.encode() + b"\n")
        self.git.stdin.flush()
        header = self.git.stdout.readline(160)
        match = re.fullmatch(rb"([a-f0-9]+) (commit|tag) ([0-9]{1,12})\n", header)
        check(match and match[1].decode() == oid, f"missing or wrong object {oid}")
        size = int(match[3])
        self.total += size
        check(size <= MAX_BODY and self.total <= MAX_TOTAL, "object size limit")
        body = self.git.stdout.read(size)
        check(len(body) == size and self.git.stdout.read(1) == b"\n", f"short read {oid}")

        digest = new(self.algorithm)
        digest.update(match[2] + b" " + str(size).encode() + b"\0")
        digest.update(body)
        check(digest.hexdigest() == oid, f"object ID mismatch {oid}")
        return match[2], body
