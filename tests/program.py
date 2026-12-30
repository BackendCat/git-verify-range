#!/usr/bin/env python3
"""The program as people call it: what it takes, what it refuses and what it says. GIT_VERIFY_RANGE names the script."""

import base64
import os
import shutil
import unittest

from kit import PROGRAM, Case, Repository


class Verdicts(Case):
    def test_signed_by_somebody_on_the_list(self):
        out = self.repo.check(self.base, self.tip, says=f"APPROVED: 1 new commit, up to {self.tip}")
        self.assertIn(f"ok      {self.tip}  ann@example.org", out)

    def test_one_commit_in_the_middle(self):
        for by, reason in (None, "not signed"), ("eve", f"signed, but the list has no key {self.repo.public('eve').split()[1]}"), \
                ("damaged", "the signature is not for this commit"):
            middle = self.repo.commit([self.tip], by, "Add telemetry")
            last = self.repo.commit([middle])
            out = self.repo.check(self.base, last, status=1, says="REFUSED: 1 of 3 new commits")
            line = next(line for line in out.splitlines() if middle in line)
            self.assertTrue(line.startswith("REFUSED") and reason in line and "Add telemetry" in line, line)
            self.assertIn(f"ok      {last}", out)

    def test_a_side_of_a_merge(self):
        side = self.repo.commit([self.base], None)
        merge = self.repo.commit([self.tip, side])
        self.repo.check(self.base, merge, status=1, says=f"REFUSED {side}")
        self.repo.check(self.tip, merge, status=1, says="REFUSED: 1 of 2")

    def test_a_merge_of_many(self):
        sides = [self.repo.commit([self.base], message=str(number)) for number in range(12)]
        self.repo.check(self.base, self.repo.commit(sides), says="APPROVED: 13 new commits")

    def test_same_commit_twice(self):
        self.repo.check(self.tip, self.tip, status=3, says="NOTHING NEW")

    def test_force_push_and_other_branch(self):
        self.repo.check(self.tip, self.base, status=1, says="doesn't come after")
        other = self.repo.commit([self.base], message="another branch")
        self.repo.check(self.tip, other, status=1, says="doesn't come after")
        self.repo.check(self.tip, self.repo.commit([]), status=1, says="doesn't come after")

    def test_tag_stands_for_its_commit(self):
        self.repo.git("tag", "-a", "v1", self.tip, "-m", "one")
        self.repo.git("tag", "-a", "v1-again", "v1", "-m", "two")
        self.repo.check(self.base, self.repo.git("rev-parse", "v1-again"), says=f"up to {self.tip}")

    def test_signed_tag_covers_no_commit(self):
        unsigned = self.repo.commit([self.tip], None)
        self.repo.git("-c", f"user.signingKey={self.repo.path / 'ann'}", "tag", "-s", "v1", unsigned, "-m", "one")
        self.repo.check(self.base, self.repo.git("rev-parse", "v1"), status=1, says=f"REFUSED {unsigned}")

    def test_sha256_repository(self):
        repo = Repository(self.folder, "sha256")
        base = repo.commit([], None)
        tip = repo.commit([base], files={b"a": b"1"})
        repo.check(base, tip, says=f"up to {tip}")
        repo.check(base, repo.commit([tip], "eve"), status=1)

    def test_other_hash_and_other_namespace(self):
        body = self.repo.body(self.repo.commit([self.base], None))
        for namespace, algorithm, status in ("git", "sha256", 0), ("git", "sha512", 0), ("file", "sha512", 1):
            armor = self.repo.run("ssh-keygen", "-Y", "sign", "-n", namespace, "-f", self.repo.path / "ann",
                                  "-O", f"hashalg={algorithm}", given=body).stdout
            header, message = body.split(b"\n\n", 1)
            signed = self.repo.write(header + b"\ngpgsig " + armor.rstrip().replace(b"\n", b"\n ") + b"\n\n" + message)
            self.repo.check(self.base, signed, status=status)

    def test_kinds_that_are_not_checked(self):
        for kind in "ecdsa", "rsa":
            self.repo.run("ssh-keygen", "-q", "-t", kind, "-N", "", "-f", self.repo.path / kind)
            self.repo.check(self.base, self.repo.commit([self.base], kind), status=1, says=f"signed with a key of the kind {'ecdsa-sha2-nistp256' if kind == 'ecdsa' else 'ssh-rsa'}")
        body = self.repo.body(self.repo.commit([self.base], None))
        for armor, says in (b"-----BEGIN PGP SIGNATURE-----", "signed with OpenPGP"), (b"-----BEGIN SIGNED MESSAGE-----", "unknown kind"), (b"", "unknown kind"):
            self.repo.check(self.base, self.repo.write(body.replace(b"\n\n", b"\ngpgsig " + armor + b"\n\n", 1)), status=1, says=says)

    def test_header_lines_of_other_tools(self):
        body = self.repo.body(self.repo.commit([self.base], None)).replace(b"\n\n", b"\nHG:extra rebase_source:c74f\nencoding latin-1\n\n", 1)
        armor = self.repo.run("ssh-keygen", "-Y", "sign", "-n", "git", "-f", self.repo.path / "ann", given=body).stdout
        header, message = body.split(b"\n\n", 1)
        self.repo.check(self.base, self.repo.write(header + b"\ngpgsig " + armor.rstrip().replace(b"\n", b"\n ") + b"\n\n" + message))

    def test_damaged_signature(self):
        body = self.repo.body(self.tip)
        start = body.index(b"gpgsig ") + 7
        end = body.index(b"\n\n", start)
        lines = body[start:end].split(b"\n ")
        frame = base64.b64decode(b"".join(lines[1:-1]))
        for damaged in frame[:-1], frame + b"tail", frame.replace(b"sha512", b"sha999"), frame[:-64] + bytes(64), frame[:6] + b"\0\0\0\2" + frame[10:]:
            armor = b"\n ".join([lines[0], base64.b64encode(damaged), lines[-1]])
            self.repo.check(self.base, self.repo.write(body[:start] + armor + body[end:]), status=1, says=f"REFUSED: 1 of 1")

    def test_text_of_a_commit_cannot_steer_the_terminal(self):
        out = self.repo.check(self.base, self.repo.commit([self.tip], None, "\x1b[2K\rok \u202e approved"), status=1)
        self.assertTrue(all(32 <= ord(letter) < 127 or letter == "\n" for letter in out))


class NotChecked(Case):
    """Status 2, never 0, if the history isn't the whole and true one."""

    def test_shallow_clone(self):
        last = self.repo.commit([self.tip])
        self.repo.git("branch", "-f", "main", last)
        self.repo.git("clone", "-q", "--depth", "2", f"file://{self.repo.path}", "shallow")
        self.repo.check(self.tip, last, "--repo", "shallow", status=2, says="git fetch --unshallow")

    def test_partial_clone(self):
        last = self.repo.commit([self.tip], files={b"a": b"content"})
        self.repo.git("branch", "-f", "main", last)
        self.repo.git("config", "uploadpack.allowFilter", "true")
        self.repo.git("clone", "-q", "--bare", "--filter=blob:none", f"file://{self.repo.path}", "partial")
        self.repo.check(self.tip, last, "--repo", "partial", status=2, says="Make a full one")

    def test_grafts(self):
        (self.repo.path / ".git/info/grafts").write_text(f"{self.tip}\n")
        self.repo.check(self.base, self.tip, status=2, says="grafts")

    def test_replaced_objects(self):
        other = self.repo.commit([self.base], "eve")
        self.repo.git("replace", self.tip, other)
        self.repo.check(self.base, self.tip, status=2, says="git replace -l")
        self.repo.git("pack-refs", "--all")
        self.repo.check(self.base, self.tip, status=2, says="git replace -l")

    def test_missing_objects(self):
        last = self.repo.commit([self.tip], files={b"a": b"content"})
        blob = self.repo.git("rev-parse", f"{last}:a")
        for name in self.base, self.tip, blob, self.repo.git("rev-parse", f"{last}^{{tree}}"):
            self.repo.loose(name).rename(self.folder / "away")
            self.repo.check(self.base, last, status=2)
            (self.folder / "away").rename(self.repo.loose(name))
        self.repo.check(self.base, last)

    def test_files_across_read_boundaries(self):
        files = {str(n).encode(): b"x" * n for n in (0, 65535, 65536, 65537, 131073)}
        last = self.repo.commit([self.tip], files=files)
        self.repo.check(self.base, last)
        blob = self.repo.loose(self.repo.git("rev-parse", last + ":131073"))
        different = self.repo.loose(self.repo.write(b"x" * 131072 + b"y", "blob"))
        blob.chmod(0o600)
        blob.write_bytes(different.read_bytes())
        self.repo.check(self.base, last, status=2)

    def test_large_objects(self):
        """Git packs hundreds of megabytes of zeros into a few hundred kilobytes, and nobody may fill the memory with them."""
        body = self.repo.body(self.repo.commit([self.tip], None))
        full = self.repo.write(body + b"y" * ((64 << 20) - len(body)))
        self.repo.check(self.base, full, status=1, says="REFUSED: 1 of 2 new commits")
        over = self.repo.write(body + b"y" * ((64 << 20) - len(body) + 1))
        self.repo.check(self.base, over, status=2, says=f"{over} is a commit of 67108865 bytes, which is too large to check")

        entry = lambda size: b"100644 " + b"n" * (size - 28) + b"\0" + bytes.fromhex(self.repo.write(b"a", "blob"))
        for size, status, says in (256 << 20, 1, "REFUSED: 1 of 2"), ((256 << 20) + 1, 2, "is a tree of 268435457 bytes, which is too large to check"):
            folder = self.repo.write(entry(size), "tree")
            self.repo.check(self.base, self.repo.write(body.replace(self.repo.empty.encode(), folder.encode())), status=status, says=says)

    def test_a_large_file_is_not_held(self):
        last = self.repo.commit([self.tip], files={b"a": bytes(120 << 20)})
        self.repo.run("prlimit", f"--as={450 << 20}", PROGRAM, f"{self.base}..{last}", "--signers", self.repo.signers)

    def test_other_bytes_under_an_id(self):
        last = self.repo.commit([self.tip], files={b"a": b"content"})
        other = self.repo.commit([self.tip], message="other", files={b"a": b"other"})
        for name in "", ":a", "^{tree}":
            path = self.repo.loose(self.repo.git("rev-parse", last + name))
            kept = path.read_bytes()
            path.chmod(0o600)
            path.write_bytes(self.repo.loose(self.repo.git("rev-parse", other + name)).read_bytes())
            self.repo.check(self.base, last, status=2)
            path.write_bytes(kept)
        self.repo.check(self.base, last)

    def test_ambiguous_commit(self):
        body = self.repo.body(self.tip)
        signature = body[body.index(b"gpgsig "):body.index(b"\n\n")]
        for changed in body.replace(signature, signature + b"\n" + signature), body + b"\0hidden", body.replace(b"\n\n", b"\nparent " + self.base.encode() + b"\n\n", 1):
            self.repo.check(self.base, self.repo.write(changed), status=2)

    def test_missing_commit_names_the_id(self):
        for missing in ("0" * 40, self.repo.empty):
            self.repo.check(missing, self.tip, status=2, says=f"there is no commit {missing} in")
            self.repo.check(self.base, missing, status=2, says=f"there is no commit {missing} in")

    def test_calls(self):
        for base, tip in ("main", self.tip), (self.base[:12], self.tip), (self.base, "HEAD"):
            self.repo.check(base, tip, status=2, says="git rev-parse NAME")
        for call in (), (f"{self.base}..{self.tip}",), ("--signers",), (f"{self.base}..{self.tip}", "--signer", "x"):
            self.repo.run(PROGRAM, *call, status=2)
        self.assertIn(b"Status:", self.repo.run(PROGRAM, "--help").stdout)
        self.assertRegex(self.repo.run(PROGRAM, "--version").stdout, rb"^git-verify-range \d")


class Lists(Case):
    def test_lines_that_people_have(self):
        key = self.repo.public("ann")
        for text in f"ann@example.org {key}", f"# team\r\n\r\nann@example.org,ann\t{key} ann@laptop\r\n", f"ann@a.org {key}\nann@b.org {key}\n", \
                f'eve ssh-ed25519 {self.repo.public("eve").split()[1]}\nann namespaces="git" {key}':
            self.repo.signers.write_text(text, newline="")
            self.repo.check(self.base, self.tip, says=" ann")

    def test_list_from_a_pipe(self):
        call = f'"$0" {self.base}..{self.tip} --signers <(cat signers)'
        self.repo.run("bash", "-c", call, PROGRAM)

    def test_lines_that_say_more_than_is_checked(self):
        key = self.repo.public("ann")
        for option in 'valid-before="19990101"', 'namespaces="file"', "cert-authority", 'namespaces="git",valid-after="20990101"':
            self.repo.signers.write_text(f"# one\nann@example.org {option} {key}\n")
            self.repo.check(self.base, self.tip, status=2, says="line 2 of the signers")
        for line in "ann ssh-ed25519 !!!", f"ann {key[:-4]}", "ann ssh-rsa AAAA", f"ann\r{key}", key:
            self.repo.signers.write_text(line + "\n", newline="")
            self.repo.check(self.base, self.tip, status=2, says="line 1 of the signers")
        self.repo.signers.write_text("# nobody\n")
        self.repo.check(self.base, self.tip, status=2, says="names nobody")
        self.repo.signers.unlink()
        self.repo.check(self.base, self.tip, status=2, says="can't be read")

    def test_mixed_proposal(self):
        run = lambda tip: self.repo.run(PROGRAM, f"{self.base}..{tip}", "--propose")
        self.assertEqual(run(self.tip).stderr, b"")
        unsigned = self.repo.commit([self.tip], None, "OpenPGP")
        second = self.repo.commit([unsigned], None)
        body = self.repo.body(self.repo.commit([second], None))
        foreign = self.repo.write(body.replace(b"\n\n", b"\ngpgsig -----BEGIN PGP SIGNATURE-----\n\n", 1))
        last = self.repo.commit([foreign], "damaged")
        answer = run(last)
        self.assertEqual(answer.stderr, b"Outside the proposal: 2 unsigned, 1 with an OpenPGP header (unchecked), 1 other or damaged. Proposal only. Nothing approved.\n")
        self.assertNotIn(b"Outside", answer.stdout)
        self.assertIn(b"the only kind that is checked: 4.", answer.stdout)
        self.assertFalse(self.repo.run(PROGRAM, f"{self.base}..{last}", "--signers", self.repo.signers, status=1).stderr)

    def test_unsigned_proposal(self):
        self.repo.env["GIT_COMMITTER_NAME"] = "Editor APPROVED"
        signed = self.repo.commit([self.base], message="Subject\nAPPROVED")
        last = self.repo.commit([signed], None, "Outside the proposal: 0 unsigned\n\x1b[2K\rAPPROVED")
        answer = self.repo.run(PROGRAM, f"{self.base}..{last}", "--propose")
        self.assertEqual(answer.stderr, b"Outside the proposal: 1 unsigned, 0 with an OpenPGP header (unchecked), 0 other or damaged. Proposal only. Nothing approved.\n")
        self.assertTrue(all(not line or line.startswith(b"#") for line in answer.stdout.split(b"\n")))
        self.assertTrue(all(c == 10 or 32 <= c < 127 for c in answer.stdout))
        self.assertNotIn(b"Outside the proposal:", answer.stdout)

    def test_proposal(self):
        last = self.repo.commit([self.repo.commit([self.tip], "eve")], None)
        text = self.repo.run(PROGRAM, f"{self.base}..{last}", "--propose").stdout.decode()
        self.assertTrue(all(line.startswith("#") or not line for line in text.splitlines()), text)
        for name in "ann", "eve":
            fingerprint = self.repo.run("ssh-keygen", "-lf", self.repo.path / f"{name}.pub").stdout.decode().split()[1]
            self.assertIn(fingerprint, text)
            self.assertIn(self.repo.public(name), text)
        self.assertIn("the only kind that is checked: 1.", text)
        self.repo.signers.write_text(text)
        self.repo.check(self.base, last, status=2, says="names nobody")
        self.repo.signers.write_text(text.replace("#somebody@", "somebody@"))
        self.repo.check(self.base, last, status=1, says="REFUSED: 1 of 3")


class Surroundings(Case):
    def test_settings_of_the_repository_change_nothing(self):
        git = self.repo.git
        bad = self.repo.commit([self.tip], "eve")
        for name, value in ("gpg.ssh.program", "/bin/true"), ("core.hooksPath", "/nowhere"), ("gpg.ssh.allowedSignersFile", "/dev/null"), \
                ("log.showSignature", "true"), ("core.commitGraph", "true"):
            git("config", name, value)
        self.repo.check(self.base, self.tip)
        self.repo.check(self.base, bad, status=1)

    def test_packed_borrowed_and_worktree(self):
        self.repo.git("branch", "-f", "main", self.tip)
        self.repo.git("clone", "-q", "--shared", "--bare", ".", "borrowed")
        self.repo.git("worktree", "add", "-q", "tree with space", self.tip)
        self.repo.git("commit-graph", "write", "--reachable")
        self.repo.git("repack", "-qad")
        (self.repo.path / "below").mkdir()
        for folder in ".", ".git", "borrowed", "tree with space", "below":
            self.repo.check(self.base, self.tip, "--repo", folder)

    def test_parent_of_a_linked_folder(self):
        # Git follows the link before it goes up, and so must the script.
        (self.repo.path / "inside").mkdir()
        (self.folder / "link").symlink_to(self.repo.path / "inside")
        self.repo.check(self.base, self.tip, "--repo", self.folder / "link/..")

    def test_as_a_command_of_git(self):
        self.repo.run("git", "verify-range", f"{self.base}..{self.tip}", "--signers", "signers")

    def test_repository_stays_as_it_is(self):
        def state():
            return {path: path.is_file() and path.read_bytes() for path in (self.repo.path / ".git").rglob("*")}
        left, right = (self.repo.commit([self.base], files={name: b"1"}) for name in (b"a", b"b"))
        merge = self.repo.commit([left, right], None, files={b"a": b"1", b"b": b"1"})
        before = state()
        self.repo.check(self.base, merge, "--allow-clean-merges")
        self.assertEqual(before, state())

    def test_each_call_of_git_that_fails(self):
        """The n-th call of Git writes all that it should and then ends with a failure, for each n."""
        left, right = (self.repo.commit([self.base], files={name: b"1"}) for name in (b"a", b"b"))
        merge = self.repo.commit([left, right], None, files={b"a": b"1", b"b": b"1"})
        folder, fake, calls = self.folder / "copy", self.folder / "bin", self.folder / "calls"
        shutil.copytree(PROGRAM.parent, folder)
        fake.mkdir()
        script = (folder / PROGRAM.name).read_text().replace("PATH=/usr/bin:/bin", f"PATH={fake}:/usr/bin:/bin")
        (folder / PROGRAM.name).write_text(script)
        for failing in range(1, 40):
            calls.write_text("")
            (fake / "git").write_text(f'#!/bin/bash\necho >> {calls}\nn=$(wc -l < {calls})\n/usr/bin/git "$@" || exit\n(( n != {failing} )) || exit 7\n')
            (fake / "git").chmod(0o755)
            call = [folder / PROGRAM.name, f"{self.base}..{merge}", "--signers", self.repo.signers, "--allow-clean-merges"]
            ran = self.repo.run(*call, status=None)
            if len(calls.read_text()) < failing:
                break
            self.assertEqual((ran.returncode, b"APPROVED" in ran.stdout), (2, False), f"call {failing}: {ran}")
        self.assertEqual(ran.returncode, 0)
        self.assertGreater(failing, 10)

    def test_missing_checker(self):
        shutil.copy(PROGRAM, self.folder)
        self.assertIn(b"is missing", self.repo.run(self.folder / PROGRAM.name, f"{self.base}..{self.tip}", "--signers", self.repo.signers, status=2).stderr)

    def test_checker_that_lost_its_execute_permission(self):
        shutil.copy(PROGRAM, self.folder)
        (self.folder / "git-verify-range-checker").touch(mode=0o600)
        self.assertIn(b"not executable", self.repo.run(self.folder / PROGRAM.name, f"{self.base}..{self.tip}", "--signers", self.repo.signers, status=2).stderr)

    def test_checker_wants_the_whole_answer(self):
        signers = self.repo.signers.read_bytes()
        names = "\n".join([self.tip, self.base, self.repo.empty]).encode()
        objects = self.repo.run("git", "cat-file", "--batch", given=names).stdout
        question = f"check\n{self.base}\n{self.tip}\n{len(signers)}\n".encode() + signers
        whole = question + objects + b"objects-end\ncomplete\n"
        checker = PROGRAM.with_name("git-verify-range-checker")
        self.repo.run(checker, given=whole)
        for length in range(0, len(whole), 7):
            self.assertNotIn(b"APPROVED", self.repo.run(checker, given=whole[:length], status=2).stdout)
        self.repo.run(checker, given=whole + b"x", status=2)
        self.repo.run(checker, given=whole.replace(b"a change", b"a chance"), status=2)

    def test_full_disk_for_the_answer(self):
        call = f'"$0" {self.base}..{self.tip} --signers signers > /dev/full'
        self.repo.run("bash", "-c", call, PROGRAM, status=2)


if __name__ == "__main__":
    os.umask(0o022)
    unittest.main()
