#!/usr/bin/env python3
"""Runs the script of the README on a made-up server, through the life of such a server, and compares the output that the README shows.
GIT_VERIFY_RANGE names the script git-verify-range."""

import pathlib
import re
import sys

from kit import Case, PROGRAM

README = pathlib.Path(__file__).resolve().parents[1] / "README.md"


def block(name):
    return re.search(rf"<!-- {name} -->\n```\w+\n(.*?)```\n", README.read_text(), re.DOTALL)[1]


def numbered(text):
    """IDs differ in each run, so each gets a number in the order in which they come."""
    known = {}
    return re.sub(r"\b[0-9a-f]{40}\b", lambda found: f"ID{known.setdefault(found[0], len(known))}", text)


class Server(Case):
    def setUp(self):
        super().setUp()
        self.push(self.tip)
        self.repo.git("clone", "-q", ".git", "app")
        self.script = block("server").replace("/srv/app", str(self.repo.path / "app")).replace("/etc/app/signers", str(self.repo.signers))

    def push(self, commit):
        self.repo.git("update-ref", "refs/heads/main", commit)

    def update(self, status, runs):
        ran = self.repo.run("bash", "-c", self.script, status=status)
        self.assertEqual(self.repo.git("-C", "app", "rev-parse", "HEAD"), runs)
        return ran.stdout.decode() + ran.stderr.decode()

    def test_output(self):
        thief = self.repo.commit([self.tip], None, "Update dependencies")
        self.push(self.repo.commit([thief], message="Round the tax per line"))
        self.assertEqual(numbered(self.update(1, self.tip)), numbered(block("output of the next script")))

    def test_life_of_a_server(self):
        self.update(0, self.tip)
        good = self.repo.commit([self.tip], message="good")
        self.push(good)
        self.update(0, good)
        self.update(0, good)
        # A theft, seen twice, and then repaired by a force push of the owner to what ran before, and one commit more.
        self.push(self.repo.commit([good], "eve"))
        self.update(1, good)
        self.update(1, good)
        repaired = self.repo.commit([good], message="repaired")
        self.push(repaired)
        self.update(0, repaired)
        # Back to an old commit, which is signed too.
        self.push(good)
        self.update(1, repaired)
        # The button of the web page.
        left, right = (self.repo.commit([repaired], files={name: b"1"}) for name in (b"a", b"b"))
        merge = self.repo.commit([left, right], None, files={b"a": b"1", b"b": b"1"})
        self.push(merge)
        self.update(0, merge)
        # Eve joins, commits, and leaves before that is deployed.
        listed = self.repo.signers.read_text()
        by_eve = self.repo.commit([merge], "eve")
        self.repo.signers.write_text(listed + f"eve {self.repo.public('eve')}\n")
        self.push(by_eve)
        self.repo.signers.write_text(listed)
        self.update(1, merge)
        self.repo.signers.write_text(listed + f"eve {self.repo.public('eve')}\n")
        self.update(0, by_eve)
        # What runs stays, although its key is gone from the list.
        self.repo.signers.write_text(listed)
        last = self.repo.commit([by_eve])
        self.push(last)
        self.update(0, last)

    def test_taking_over_a_commit_of_a_bot(self):
        bot = self.repo.commit([self.tip], None, "Bump a library", files={b"lock": b"2"})
        self.repo.git("-C", "app", "fetch", "-q", "origin", bot)
        self.repo.git("-C", "app", "-c", "gpg.format=ssh", "-c", f"user.signingKey={self.repo.path / 'ann'}", "cherry-pick", "-S", bot)
        taken = self.repo.git("-C", "app", "rev-parse", "HEAD")
        self.repo.git("fetch", "-q", "app", taken)
        self.repo.check(self.tip, taken)

    def test_git_takes_what_the_readme_says(self):
        self.push(self.repo.commit([self.repo.commit([self.tip], None)]))
        self.repo.git("-C", "app", "-c", f"gpg.ssh.allowedSignersFile={self.repo.signers}", "pull", "-q", "--ff-only", "--verify-signatures")

    def test_a_line_with_git_log(self):
        line = '! git log --format=%G? "$0" | grep -qv G'
        unsigned = self.repo.commit([self.repo.commit([self.tip], None)])
        for span, status in (f"{self.tip}..{unsigned}", 1), (f"{self.tip}..{self.tip}", 0), (f"{self.tip}..{self.base}", 0), ("no..such", 0):
            self.repo.run("bash", "-c", line, span, status=status)

    def test_statuses_and_versions(self):
        text = README.read_text()
        statuses = self.repo.run(PROGRAM, "--help").stdout.decode().split("Status:", 1)[1]
        for status in range(4):
            self.assertRegex(text, rf"(?m)^\| *{status} *\|")
            self.assertRegex(statuses, rf"(?m)^ *{status} +\S")
        version = self.repo.run(PROGRAM, "--version").stdout.decode().split()[1]
        self.assertEqual(set(re.findall(r"git-verify-range-(\d+\.\d+\.\d+)", text)), {version})


if __name__ == "__main__":
    import unittest
    sys.exit(unittest.main())
