#!/usr/bin/python3 -I
"""Create a disposable primary and signing subkey. Never use a host keyring."""

from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from histories import Fixture, TOOL
from reader.openpgp import WEB, status


class OpenPGP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = tempfile.TemporaryDirectory(dir=Path.cwd())
        cls.addClassCleanup(root.cleanup)
        cls.repo = Fixture(Path(root.name), "sha1")
        cls.base = cls.repo.create([], "unsigned", "base")
        cls.ring = Path(root.name) / "fixture.gpg"
        home = Path(root.name) / "pgp"
        home.mkdir(mode=0o700)
        cls.command = ["gpg", "--no-options", "--homedir", home, "--batch",
                       "--pinentry-mode", "loopback", "--passphrase", ""]
        cls.repo.run(*cls.command, "--quick-gen-key", "Test <test@example.invalid>", "ed25519", "cert", "0")
        records = cls.repo.run(*cls.command, "--with-colons", "--list-keys").stdout.splitlines()
        cls.pin = next(line.split(b":")[9].decode() for line in records if line.startswith(b"fpr:"))
        cls.repo.run(*cls.command, "--quick-add-key", cls.pin, "ed25519", "sign", "0")
        cls.ring.write_bytes(cls.repo.run(*cls.command, "--export", cls.pin).stdout)
        cls.options = ("--openpgp-keyring", cls.ring, "--openpgp-signer", cls.pin)
        payload = cls.repo.body(cls.repo.create([cls.base], "unsigned", "test"))
        header, message = payload.split(b"\n\n", 1)
        armor = cls.repo.run(*cls.command, "--armor", "--detach-sign", content=payload).stdout
        cls.body = header + b"\ngpgsig " + armor.replace(b"\n", b"\n ") + b"\n\n" + message
        cls.tip = cls.repo.write(cls.body)

    def test_primary(self):
        self.repo.check(self.base, self.tip, codes=(1,))
        report = self.repo.check(self.base, self.tip, *self.options, codes=(0,))
        row = report["commits"][0]
        self.assertFalse(report["ssh_approved"] or row["allowed"])
        self.assertTrue(row["accepted"])
        self.assertEqual(row["gnupg"]["primary"], self.pin)
        self.assertNotEqual(row["gnupg"]["signer"], self.pin)
        run = self.repo.run(TOOL, self.base + ".." + self.tip, *self.options, "--json")
        self.assertTrue(json.loads(run.stdout)["approved"])
        text = self.repo.run(TOOL, self.base + ".." + self.tip, *self.options).stdout
        self.assertIn(b"GnuPG pinned primary " + self.pin.encode(), text)
        self.assertNotIn(b"unsupported", text)

    def test_refuse(self):
        bad = self.repo.write(self.body + b"\xff")
        self.repo.check(self.base, bad, *self.options, codes=(1,))
        self.repo.check(self.base, self.tip, *self.options[:-1], "A"*40, codes=(1,))
        self.repo.check(self.base, self.tip, *self.options[:-1], next(iter(WEB)), codes=(2,))
        self.repo.check(self.base, self.tip, *self.options[:-1], self.pin[-16:], codes=(2,))
        self.repo.check(self.base, self.tip, *self.options[:2], codes=(2,))

    def test_status(self):
        raw = (f"[GNUPG:] NEWSIG\n[GNUPG:] GOODSIG test\n"
               f"[GNUPG:] VALIDSIG {self.pin} date 1 0 4 0 22 8 00 {self.pin}\n").encode()
        self.assertTrue(status(raw, [self.pin])["accepted"])
        for altered in (raw * 2, raw + b"[GNUPG:] REVKEYSIG\n", raw + b"[GNUPG:] EXPKEYSIG\n",
                        raw.replace(b" 8 ", b" 2 "), raw.replace(b" 00 ", b" 01 ")):
            self.assertIsNone(status(altered, [self.pin]))


if __name__ == "__main__":
    unittest.main()
