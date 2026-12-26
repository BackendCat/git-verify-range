#!/usr/bin/python3 -I
"""Each mutant must reach a behavioral assertion in its named case."""

from pathlib import Path
import shutil
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
FAULTS = [
    ("judge.py", "parents = history.commits[oid].parents", "parents = history.commits[oid].parents[:1]", "merge_side"),
    ("history.py", "done.add(oid)", "done.add(oid)\n            if oid == self.base: node.parents.clear()",
     "missing_ancestor_even_for_equal_pins"),
    ("store.py", "digest.hexdigest() == oid", "True", "wrong_body_at_right_path"),
    ("refs.py", "object_id(raw, len(pin)) == pin", "True", "moved_loose_tag"),
    ("signatures.py", 'namespace == b"git"', "True", "other_namespace_and_hash"),
    ("signatures.py", "if valid:", "if valid or listed:", "unlisted_is_distinct_from_invalid"),
    ("signatures.py", """parts[0] == b'namespaces="git"'""", 'parts[0] != ED', "refuse_unchecked_signer_rules"),
    ("history.py", "and armor is None", "", "duplicate_signature"),
    ("judge.py", "positions[history.base], positions[history.tip]", "positions[history.tip], positions[history.tip]",
     "equal_and_reversed"),
    ("judge.py", "node.parents, **signed", "node.parents[:2], **signed", "octopus_and_boundary"),
    ("judge.py", "field(node.body)", 'field(node.body + b"x")', "signed_diamond"),
    ("judge.py", "field(tag.target.encode())", "field(oid.encode())", "packed_tags_and_tag_chain"),
    ("judge.py", "field(raw)", 'field(raw.replace(b"team", b"unit"))', "policy_key_not_identity"),
    ("signatures.py", "self.key + self.signature", "self.key + bytes(64)", "signed_diamond"),
    ("merge.py", "expected == node.tree", "True", "merge/added_file"),
    ("merge.py", "len(candidates) != 1", "False", "merge/multiple_bases"),
    ("merge.py", "run.returncode == 1", "False", "merge/attributes_and_config_do_not_resolve_conflicts"),
    ("decision.py", 'all(row["accepted"]', 'any(row["accepted"]', "merge/unsigned_side"),
    ("openpgp.py", "primary in pins", "True", "pgp/refuse"),
    ("openpgp.py", 'valid[10] != b"00"', "False", "pgp/status"),
]


def trial(folder, case):
    group, _, name = case.rpartition("/")
    suite, cls = {"": ("cases", "Cases"), "merge": ("merges", "Merges"),
                  "pgp": ("pgp", "OpenPGP")}[group]
    run = subprocess.run([folder / "tests" / (suite + ".py"), cls + ".test_" + name], cwd=folder,
                         capture_output=True, timeout=15)
    return run.returncode, run.stderr.decode()


def main():
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
        root = Path(name)
        for part in ["tests", "reader"]:
            shutil.copytree(SOURCE / part, root / part, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(SOURCE / "gitrange", root)
        shutil.copy2(SOURCE / "gitrange-static", root)
        (root / ".cache").mkdir()
        shutil.copy2(SOURCE / ".cache/judge", root / ".cache/judge")
        for filename, old, new, case in FAULTS:
            path = root / "reader" / filename
            source = path.read_text()
            code, reason = trial(root, case)
            if code or source.count(old) != 1:
                raise RuntimeError(f"invalid control {case} {reason}")
            changed = source.replace(old, new)
            compile(changed, str(path), "exec")
            path.write_text(changed)
            code, reason = trial(root, case)
            if code != 1 or "AssertionError" not in reason or "Traceback (most recent call last):\\n" in reason:
                raise RuntimeError(f"unexpected outcome {case} {reason}")
            print("caught", case)
            path.write_text(source)


if __name__ == "__main__":
    main()
