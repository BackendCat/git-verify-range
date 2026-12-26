"""Supply hash-checked commit and tag bodies from a stable local object store."""

from contextlib import contextmanager
from hashlib import new
from pathlib import Path
import os
import re
import stat
import subprocess
import tempfile
import zlib

MAX_BODY = 8 << 20
MAX_TOTAL = 512 << 20
MAX_CONTENTS = 4 << 30
MAX_NODES = 250_000
MAX_EDGES = 1_000_000
MAX_PACKS = 4096
GIT = ["/usr/bin/git", "--git-dir=.", "--no-replace-objects", "--no-lazy-fetch", "cat-file"]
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
        command = [*GIT, "--batch"]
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


def require_empty_tree(view, oid):
    # Git synthesizes this object even in a store without a single file.
    loose = view / oid[:2] / oid[2:]
    if loose.exists():
        decoder = zlib.decompressobj()
        with loose.open("rb") as stream:
            try:
                data = decoder.decompress(stream.read(4096), 8)
            except zlib.error as exc:
                raise Incomplete(f"corrupt empty tree {oid}") from exc
            check(data == b"tree 0\0" and decoder.eof and not decoder.unused_data
                  and not stream.read(1), f"corrupt empty tree {oid}")
        return

    command = [*GIT, "--batch-all-objects", "--unordered", "--batch-check=%(objectname)"]
    with subprocess.Popen(command, cwd=view.parent, env=CLEAN, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as inventory:
        try:
            target = oid.encode() + b"\n"
            for entry in inventory.stdout:
                if entry == target:
                    return
            raise Incomplete(f"missing empty tree {oid}")
        finally:
            if inventory.poll() is None:
                inventory.kill()


class Store:
    def __init__(self, source, view, width, git):
        self.source = source
        self.view = view
        self.width = width
        self.algorithm = "sha1" if width == 40 else "sha256"
        self.git = git
        self.total = 0
        self.contents = 0

    def read(self, oid, expected=None):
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
        match = re.fullmatch(rb"([a-f0-9]+) (commit|tag|tree|blob) ([0-9]{1,12})\n", header)
        check(match and match[1].decode() == oid, f"missing or wrong object {oid}")
        kind = match[2]
        check(kind in (b"commit", b"tag") if expected is None else kind == expected,
              f"wrong object type {oid}")
        size = int(match[3])
        if expected is None:
            self.total += size
            check(self.total <= MAX_TOTAL, "history size limit")
        else:
            self.contents += size
            check(self.contents <= MAX_CONTENTS, "content size limit")

        digest = new(self.algorithm)
        digest.update(kind + b" " + str(size).encode() + b"\0")
        body = b""
        if kind == b"blob":
            remaining = size
            while remaining:
                block = self.git.stdout.read(min(1 << 20, remaining))
                check(block, f"short blob {oid}")
                digest.update(block)
                remaining -= len(block)
        else:
            check(size <= MAX_BODY, "object size limit")
            body = self.git.stdout.read(size)
            check(len(body) == size, f"short read {oid}")
            digest.update(body)
        check(self.git.stdout.read(1) == b"\n", f"missing delimiter {oid}")
        check(digest.hexdigest() == oid, f"object ID mismatch {oid}")
        if kind == b"tree" and not size:
            require_empty_tree(self.view, oid)
        return kind, body
