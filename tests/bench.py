#!/usr/bin/python3 -I
"""Time the entire CLI on packed, signed commits. Setup needs python-cryptography."""

from base64 import b64encode
from hashlib import sha1, sha512
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time
import zlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

sys.path.insert(0, str(Path(__file__).resolve().parent))
from histories import Fixture, TOOL


def field(data):
    return len(data).to_bytes(4, "big") + data


def signed(key, public, headers, message):
    prefix = field(b"git") + field(b"") + field(b"sha512")
    digest = sha512(headers + b"\n" + message).digest()
    signature = key.sign(b"SSHSIG" + prefix + field(digest))
    data = b"SSHSIG\0\0\0\1" + field(public) + prefix + field(field(b"ssh-ed25519") + field(signature))
    return (headers + b"gpgsig -----BEGIN SSH SIGNATURE-----\n " + b64encode(data)
            + b"\n -----END SSH SIGNATURE-----\n\n" + message)


def main(root):
    repo = Fixture(root, "sha1")
    key = Ed25519PrivateKey.generate()
    public = field(b"ssh-ed25519") + field(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    repo.policy.write_bytes(b"bench ssh-ed25519 " + b64encode(public) + b"\n")
    base = parent = repo.create([], "unsigned", "base")
    identity = "Bench <bench@example.invalid> 1700000000 +0000"
    for i in range(10000):
        header = (f"tree {repo.tree}\nparent {parent}\nauthor {identity}\ncommitter {identity}\n").encode()
        body = signed(key, public, header, f"revision {i}\n".encode())
        raw = b"commit %d\0" % len(body) + body
        parent = sha1(raw).hexdigest()
        path = repo.loose(parent)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(zlib.compress(raw))
    repo.git("update-ref", "refs/heads/main", parent)
    repo.git("repack", "-ad")
    repo.git("verify-commit", parent)
    for _ in range(3):
        start = time.monotonic()
        run = subprocess.run([TOOL, f"{base}..{parent}", "--signers", repo.policy, "--json"],
                             cwd=repo.path, env=repo.env, capture_output=True, timeout=120)
        elapsed = time.monotonic() - start
        report = json.loads(run.stdout)
        assert run.returncode == 0 and report["approved"] and len(report["commits"]) == 10000
        assert all(row["valid"] and row["allowed"] for row in report["commits"])
        print(f"10000 Ed25519 SHA-1 commits, {elapsed:.3f} seconds", flush=True)

    for _ in range(3):
        start = time.monotonic()
        run = subprocess.run([TOOL.with_name("gitrange-static"), f"{base}..{parent}", repo.path, repo.policy],
                             cwd=repo.path, env=repo.env, capture_output=True, timeout=120)
        elapsed = time.monotonic() - start
        assert run.returncode == 0 and b"APPROVE 10000 commits" in run.stdout
        assert run.stdout.count(b" allowed ") == 10000
        print(f"static 10000 Ed25519 SHA-1 commits, {elapsed:.3f} seconds", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
        main(Path(name))
