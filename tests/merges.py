#!/usr/bin/env python3
"""--allow-clean-merges: which merges without a signature on the list are taken. GIT_VERIFY_RANGE names the script."""

import unittest

from kit import Case

OPTION = "--allow-clean-merges"


class Merges(Case):
    def sides(self, before, left, right):
        base = self.repo.commit([self.base], None, files=before)
        return base, self.repo.commit([base], files=left), self.repo.commit([base], files=right)

    def test_clean(self):
        base, left, right = self.sides({}, {b"a": b"1"}, {b"b": b"2"})
        merge = self.repo.commit([left, right], None, files={b"a": b"1", b"b": b"2"})
        self.repo.check(base, merge, status=1, says=f"REFUSED {merge}  not signed")
        self.repo.check(base, merge, OPTION, says=f"ok      {merge}  a merge, and Git makes the same one again")

    def test_an_added_or_a_changed_file(self):
        base, left, right = self.sides({}, {b"a": b"1"}, {b"b": b"2"})
        for files in {b"a": b"1", b"b": b"2", b"c": b"3"}, {b"a": b"1", b"b": b"3"}, {b"a": b"1"}:
            self.repo.check(base, self.repo.commit([left, right], None, files=files), OPTION, status=1, says="REFUSED: 1 of 3")

    def test_an_unsigned_side(self):
        base, left, _ = self.sides({}, {b"a": b"1"}, {})
        side = self.repo.commit([base], None, files={b"b": b"2"})
        merge = self.repo.commit([left, side], None, files={b"a": b"1", b"b": b"2"})
        self.repo.check(base, merge, OPTION, status=1, says=f"REFUSED {side}")

    def test_any_signed_branch_can_be_merged(self):
        """What docs/guarantees.md names as not promised: nobody has to have meant this branch for main."""
        forgotten = self.repo.commit([self.base], files={b"experiment": b"1"})
        merge = self.repo.commit([self.tip, forgotten], None, files={b"experiment": b"1"})
        self.repo.check(self.tip, merge, status=1)
        self.repo.check(self.tip, merge, OPTION, says="APPROVED: 2 new commits")

    def test_a_conflict(self):
        base, left, right = self.sides({b"x": b"old\n"}, {b"x": b"left\n"}, {b"x": b"right\n"})
        with_marks = self.repo.run("git", "merge-tree", "--write-tree", left, right, status=1).stdout.split()[0].decode()
        kept = self.repo.empty
        self.repo.empty = with_marks
        merge = self.repo.commit([left, right], None)
        self.repo.empty = kept
        self.repo.check(base, merge, OPTION, status=1)
        self.repo.check(base, self.repo.commit([left, right], None, files={b"x": b"left\n"}), OPTION, status=1)

    def test_attributes_resolve_no_conflict(self):
        rule = {b".gitattributes": b"x merge=union\n"}
        base, left, right = self.sides(rule | {b"x": b"old\n"}, rule | {b"x": b"left\n"}, rule | {b"x": b"right\n"})
        (self.repo.path / ".git/info/attributes").write_text("x merge=union\n")
        merge = self.repo.commit([left, right], None, files=rule | {b"x": b"left\nright\n"})
        self.repo.check(base, merge, OPTION, status=1)

    def test_a_renamed_file(self):
        base, left, right = self.sides({b"old": b"1\n2\n3\n4\n"}, {b"new": b"1\n2\n3\n4\n"}, {b"old": b"1\n2\n3\n5\n"})
        self.repo.check(base, self.repo.commit([left, right], "eve", files={b"new": b"1\n2\n3\n5\n"}), OPTION)

    def test_several_common_ancestors(self):
        base, left, right = self.sides({}, {b"a": b"1"}, {b"b": b"2"})
        both = {b"a": b"1", b"b": b"2"}
        one, two = self.repo.commit([left, right], files=both), self.repo.commit([right, left], files=both)
        self.repo.check(base, self.repo.commit([one, two], None, files=both), OPTION, status=1)

    def test_no_common_ancestor_and_three_parents(self):
        base, left, right = self.sides({}, {b"a": b"1"}, {b"b": b"2"})
        alone = self.repo.commit([], files={b"c": b"3"})
        self.repo.check(base, self.repo.commit([left, alone], None, files={b"a": b"1", b"c": b"3"}), OPTION, status=1)
        self.repo.check(base, self.repo.commit([left, right, alone], None), OPTION, status=1)


class Sha256(Merges):
    algorithm = "sha256"


if __name__ == "__main__":
    unittest.main()
