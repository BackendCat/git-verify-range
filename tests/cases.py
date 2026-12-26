#!/usr/bin/python3 -I
"""End-to-end tests against Git and a disposable, isolated local store."""

from base64 import b64decode, b64encode
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from histories import Fixture, TOOL


class Cases(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.repo = Fixture(self.root, "sha1")
        self.base = self.repo.create([], "unsigned", "base")
        self.tip = self.repo.create([self.base], "allowed", "signed")

    def test_merge_side(self):
        hidden = self.repo.create([self.base], "unsigned", "side")
        tip = self.repo.create([self.tip, hidden], "allowed", "merge")
        self.repo.git("verify-commit", tip)
        report = self.repo.check(self.base, tip, codes=(1,))
        states = {row["oid"]: row["status"] for row in report["commits"]}
        self.assertEqual(states, {self.tip: "allowed", hidden: "unsigned", tip: "allowed"})

    def test_octopus_and_boundary(self):
        sides = [self.repo.create([self.base], "allowed", str(i)) for i in range(12)]
        tip = self.repo.create(sides, "allowed", "octopus")
        args = ["rev-list", "--parents", "--reverse", "--full-history", "--boundary"]
        lines = self.repo.git(*args, f"{self.base}..{tip}").splitlines()
        self.assertIn("-" + self.base, lines)
        expected = {line[0]: line[1:] for line in map(str.split, lines) if line[0][0] != "-"}
        report = self.repo.check(self.base, tip, codes=(0,))
        self.assertEqual(len(report["commits"]), 13)
        self.assertEqual({c["oid"]: c["parents"] for c in report["commits"]}, expected)

    def test_equal_and_reversed(self):
        self.assertEqual(self.repo.check(self.base, self.base, codes=(0,))["commits"], [])
        self.assertFalse(self.repo.check(self.tip, self.base, codes=(1,))["ancestor"])
        self.repo.check(self.tip, self.base, "--allow-non-ancestor", codes=(0,))

    def test_packed_tags_and_tag_chain(self):
        repo = self.repo
        repo.git("tag", "-s", "inner", self.tip, "-m", "inner")
        repo.git("tag", "-a", "outer", "inner", "-m", "outer")
        repo.git("verify-tag", "inner")
        repo.git("pack-refs", "--all")
        repo.git("repack", "-ad")
        pin = repo.git("rev-parse", "outer")
        report = repo.check(self.base, pin, "--tag", "outer", codes=(0,))
        self.assertEqual(report["tip"], self.tip)
        self.assertEqual([t["status"] for t in report["tags"]], ["unsigned", "allowed"])
        repo.git("tag", "-f", "outer", self.base)
        repo.check(self.base, pin, "--tag", "outer", codes=(2,))
        repo.check(self.base, pin, codes=(0,))

    def test_moved_loose_tag(self):
        self.repo.git("tag", "latest", self.base)
        self.repo.check(self.base, self.tip, "--tag", "latest", codes=(2,))
        self.repo.git("tag", "-f", "latest", self.tip)
        self.repo.check(self.base, self.tip, "--tag", "latest", codes=(0,))

    def test_signed_tag_does_not_rescue_commit(self):
        oid = self.repo.create([self.tip], "unsigned", "unsigned")
        self.repo.git("tag", "-s", "release", oid, "-m", "tag")
        pin = self.repo.git("rev-parse", "release")
        report = self.repo.check(self.base, pin, codes=(1,))
        self.assertTrue(report["tags"][0]["allowed"])

    def test_unlisted_is_distinct_from_invalid(self):
        unknown = self.repo.create([self.tip], "unlisted", "unlisted")
        bad = self.repo.create([unknown], "invalid", "bad")
        report = self.repo.check(self.tip, bad, codes=(1,))
        self.assertEqual([(c["status"], c["valid"]) for c in report["commits"]],
                         [("invalid", False), ("unlisted", True)])
        self.assertTrue(all(not c["principals"] for c in report["commits"]))

    def test_sha256_and_amend(self):
        repo = Fixture(self.root, "sha256")
        repo.git("commit", "-q", "--allow-empty", "-m", "base")
        repo.git("commit", "-q", "--allow-empty", "-S", "-m", "signed")
        repo.git("commit", "-q", "--allow-empty", "--amend", "-S", "-m", "replacement")
        repo.git("tag", "-s", "-m", "release", "v2")
        repo.git("verify-commit", "HEAD")
        repo.git("verify-tag", "v2")
        base, tag = repo.git("rev-parse", "HEAD^", "v2").splitlines()
        report = repo.check(base, tag, codes=(0,))
        self.assertEqual(report["object_format"], "sha256")
        self.assertTrue(report["tags"][0]["allowed"])
        self.assertEqual(report["commits"][0]["principals"], ["release"])

    def test_duplicate_signature(self):
        raw = self.repo.body(self.tip)
        lines = raw[raw.index(b"gpgsig "):raw.index(b"\n\n")]
        doubled = self.repo.write(raw.replace(lines, lines + b"\n" + lines))
        result = self.repo.check(self.base, doubled, codes=(2,))
        self.assertIn("ambiguous signature", result["error"])

    def test_nul_and_misplaced_parent(self):
        raw = self.repo.body(self.tip)
        for modified in [raw + b"\0suffix", raw.replace(b"\n\n", b"\nparent " + self.base.encode() + b"\n\n")]:
            self.repo.check(self.base, self.repo.write(modified), codes=(2,))

    def test_refuse_unchecked_signer_rules(self):
        original = self.repo.policy.read_text()
        for option in ['valid-before="19990101"', 'namespaces="file"', "cert-authority"]:
            self.repo.policy.write_text(original.replace('namespaces="git"', option))
            result = self.repo.check(self.base, self.tip, codes=(2,))
            self.assertIn("signer line", result["error"])

    def test_missing_ancestor_even_for_equal_pins(self):
        self.repo.loose(self.base).rename(self.root / "away")
        result = self.repo.check(self.tip, self.tip, codes=(2,))
        self.assertIn(self.base, result["error"])

    def test_shallow_cut(self):
        (self.repo.path / ".git/shallow").write_text(self.tip + "\n")
        self.repo.loose(self.base).rename(self.root / "away")
        self.repo.check(self.base, self.tip, codes=(2,))

    def test_wrong_body_at_right_path(self):
        other = self.repo.create([self.base], "allowed", "other")
        path = self.repo.loose(self.tip)
        path.rename(self.root / "original")
        path.write_bytes(self.repo.loose(other).read_bytes())
        report = self.repo.check(self.base, self.tip, codes=(2,))
        self.assertIn("mismatch", report["error"])

    def test_corrupt_compressed_object(self):
        path = self.repo.loose(self.tip)
        path.rename(self.root / "original")
        path.write_bytes(b"truncated")
        self.repo.check(self.base, self.tip, codes=(2,))

    def test_wrong_object_type(self):
        self.repo.check(self.base, self.repo.tree, codes=(2,))
        tag = self.repo.write(b"object " + self.tip.encode() + b"\ntype tag\ntag wrong\n\nx", "tag")
        self.repo.check(self.base, tag, codes=(2,))

    def test_ambient_config_and_replacements(self):
        repo = self.repo
        side = repo.create([self.base], "unsigned", "side")
        tip = repo.create([side], "allowed", "signed")
        repo.git("replace", side, self.tip)
        repo.git("config", "gpg.ssh.program", "/does/not/exist")
        repo.git("config", "core.hooksPath", "/does/not/exist")
        repo.git("config", "mailmap.file", "/does/not/exist")
        (repo.path / ".git/info/grafts").write_text(f"{tip} {self.base}\n")
        (repo.path / ".git/shallow").write_text(tip + "\n")
        (repo.path / ".git/config").write_text("not a git configuration\n")
        report = repo.check(self.base, tip, codes=(1,))
        self.assertEqual([c["oid"] for c in report["commits"]], [tip, side])

    def test_other_namespace_and_hash(self):
        for namespace, digest, status in [("git", "sha256", 0), ("file", "sha512", 1),
                                          ("relabeled", "sha512", 1)]:
            payload = self.repo.body(self.base)
            armor = self.repo.run("ssh-keygen", "-Y", "sign", "-n",
                                  "git" if namespace == "relabeled" else namespace, "-f",
                                  self.repo.key, "-O", "hashalg=" + digest, content=payload).stdout
            header, message = payload.split(b"\n\n", 1)
            if namespace == "relabeled":
                lines = armor.splitlines()
                frame = b64decode(b"".join(lines[1:-1]))
                altered = frame.replace(b"\0\0\0\x03git", b"\0\0\0\x03app")
                self.assertNotEqual(altered, frame)
                armor = b"\n".join([lines[0], b64encode(altered), lines[-1]])
            wrapped = armor.rstrip().replace(b"\n", b"\n ")
            oid = self.repo.write(header + b"\ngpgsig " + wrapped + b"\n\n" + message)
            self.repo.check(self.base, oid, "--allow-non-ancestor", codes=(status,))

    def test_signed_message_and_empty_signature(self):
        for armor in (b"-----BEGIN PGP SIGNATURE-----", b"-----BEGIN SIGNED MESSAGE-----", b""):
            raw = self.repo.body(self.base).replace(b"\n\n", b"\ngpgsig " + armor + b"\n\n")
            row = self.repo.check(self.base, self.repo.write(raw), "--allow-non-ancestor", codes=(1,))
            self.assertEqual(row["commits"][0]["status"], "unsupported" if armor else "invalid")

    def test_refuse_nonpins(self):
        for base in (self.base[:12], "HEAD", "refs/tags/v1", "0" * 40):
            self.repo.check(base, self.tip, codes=(2,))

    def test_human_output(self):
        text = self.repo.run(TOOL, self.base + ".." + self.tip, "--signers", self.repo.policy).stdout
        self.assertIn(b"APPROVE", text)
        self.assertIn(self.tip.encode(), text)
        self.assertIn(b"allowed ssh-ed25519 SHA256:", text)

    def test_missing_base_tree(self):
        self.repo.loose(self.repo.tree).rename(self.root / "away")
        self.repo.check(self.tip, self.tip, codes=(2,))

    def test_corrupt_empty_tree(self):
        path = self.repo.loose(self.repo.tree)
        path.rename(self.root / "away")
        path.write_bytes(b"truncated")
        self.repo.check(self.base, self.tip, codes=(2,))

    def test_full_content_closure(self):
        repo = self.repo
        blob = repo.git("hash-object", "-w", "--stdin", content=b"\x00data\n" * 200000)
        tree = repo.git("mktree", content=f"100644 blob {blob}\tfile\n".encode())
        repo.tree = repo.git("mktree", content=f"040000 tree {tree}\tdir\n".encode())
        tip = repo.create([self.tip], "allowed", "tree")
        report = repo.check(self.base, tip, codes=(0,))
        self.assertEqual(report["contents"]["trees"], 3)
        self.assertEqual(report["contents"]["blobs"], 1)
        repo.loose(blob).rename(self.root / "away")
        repo.check(self.base, tip, codes=(2,))
        other = repo.git("hash-object", "-w", "--stdin", content=b"other")
        repo.loose(blob).write_bytes(repo.loose(other).read_bytes())
        report = repo.check(self.base, tip, codes=(2,))
        self.assertIn("mismatch", report["error"])

    def test_bad_tree(self):
        for body in (b"100644 file\0short", b"100644 a/b\0" + bytes.fromhex(self.repo.tree),
                     b"100644 file\0" + bytes.fromhex(self.repo.tree)):
            self.repo.tree = self.repo.write(body, "tree")
            oid = self.repo.create([], "allowed", "tree")
            self.repo.check(oid, oid, codes=(2,))

    def test_external_gitlink(self):
        external = "1" * 40
        self.repo.tree = self.repo.git("mktree", content=f"160000 commit {external}\tchild\n".encode())
        tip = self.repo.create([self.tip], "allowed", "submodule")
        report = self.repo.check(self.base, tip, codes=(0,))
        self.assertEqual(report["contents"]["external_gitlinks"], [external])

    def test_sha256_pack(self):
        repo = Fixture(self.root, "sha256")
        base = repo.create([], "unsigned", "base")
        blob = repo.git("hash-object", "-w", "--stdin", content=b"project")
        repo.tree = repo.git("mktree", content=f"100755 blob {blob}\ttool\n".encode())
        tip = repo.create([base], "allowed", "packed")
        repo.git("tag", "pin", tip)
        repo.git("repack", "-ad")
        self.assertFalse(repo.loose(tip).exists())
        report = repo.check(base, tip, "--tag", "pin", codes=(0,))
        self.assertEqual(report["contents"]["blobs"], 1)

    def test_no_indirection(self):
        repo = self.repo
        repo.git("tag", "pin", self.tip)
        path = repo.path / ".git/refs/tags/pin"
        original = self.root / "tag"
        path.rename(original)
        path.symlink_to(original)
        repo.check(self.base, self.tip, "--tag", "pin", codes=(2,))
        loose = repo.loose(self.tip)
        loose.rename(self.root / "away")
        loose.symlink_to(self.root / "away")
        repo.check(self.base, self.tip, codes=(2,))

    def test_signed_diamond(self):
        side = self.repo.create([self.base], "allowed", "side")
        merge = self.repo.create([self.tip, side], "allowed", "diamond")
        rows = self.repo.check(self.base, merge, codes=(0,))["commits"]
        expected = self.repo.git("rev-list", f"{self.base}..{merge}").splitlines()
        self.assertCountEqual([row["oid"] for row in rows], expected)
        self.assertEqual(len(rows), 3)

    def test_malformed_ssh(self):
        raw = self.repo.body(self.tip)
        start = raw.index(b"gpgsig ") + len(b"gpgsig ")
        end = raw.index(b"\n\n", start)
        lines = raw[start:end].split(b"\n ")
        frame = b64decode(b"".join(lines[1:-1]))
        damaged = [frame[:-1], frame + b"tail", frame.replace(b"sha512", b"sha999"),
                   frame[:6] + b"\0\0\0\2" + frame[10:], frame[:10] + b"\xff" * 4 + frame[14:]]
        for encoded in [b"!!!", *map(b64encode, damaged)]:
            broken = b"\n ".join([lines[0], encoded, lines[-1]])
            oid = self.repo.write(raw[:start] + broken + raw[end:])
            report = self.repo.check(self.base, oid, codes=(1,))
            self.assertEqual(report["commits"][0]["status"], "invalid")

    def test_policy_key_not_identity(self):
        policy = self.repo.policy
        key = self.repo.key.with_suffix(".pub").read_text()
        policy.write_text("# independent labels\n\nteam,release " + key)
        report = self.repo.check(self.base, self.tip, codes=(0,))
        self.assertEqual(report["commits"][0]["principals"], ["team", "release"])
        for malformed in ["", "role ssh-ed25519 !!!", "a " + key + "b " + key, "role ssh-rsa AAAA"]:
            policy.write_text(malformed)
            self.repo.check(self.base, self.tip, codes=(2,))

    def test_temporal_policy_refused(self):
        repo = self.repo
        native = repo.policy.read_text()
        for option in ['valid-before="20010101"', 'valid-after="20300101"']:
            repo.policy.write_text(native.replace('namespaces="git"', option))
            repo.run("git", "verify-commit", self.tip, codes=(1,))
            repo.check(self.base, self.tip, codes=(2,))

    def test_limits(self):
        raw = self.repo.body(self.base)
        huge = raw.replace(b"\n\n", b"\nextra " + b"x" * (1 << 20) + b"\n\n")
        self.repo.check(self.base, self.repo.write(huge), codes=(2,))
        self.repo.policy.write_bytes(b"#" * (1 << 20) + b"\n" + self.repo.policy.read_bytes())
        self.repo.check(self.base, self.tip, codes=(2,))

    def test_missing_tag_target(self):
        self.repo.git("tag", "-a", "new", self.tip, "-m", "annotated")
        tag = self.repo.git("rev-parse", "new")
        self.repo.loose(self.tip).rename(self.root / "hidden")
        self.repo.check(self.base, tag, "--allow-non-ancestor", codes=(2,))

    def test_corrupt_pack(self):
        repo = self.repo
        repo.git("tag", "pin", self.tip)
        repo.git("repack", "-ad")
        pack, = (repo.objects / "pack").glob("*.pack")
        self.assertFalse(repo.loose(self.tip).exists())
        original = pack.rename(self.root / "original")
        pack.write_bytes(original.read_bytes()[:16])
        repo.check(self.base, self.tip, codes=(2,))


if __name__ == "__main__":
    unittest.main()
