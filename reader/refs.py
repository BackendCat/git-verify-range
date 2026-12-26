"""An optional comparison against one literal local tag. Pins drive the walk."""

import os
import re

from .store import check, directory, regular, object_id


def compare_tag(home, name, pin):
    check(re.fullmatch(r"[A-Za-z0-9_+-][A-Za-z0-9./_+-]*", name) and ".." not in name
          and not name.endswith(".") and all(part and not part.startswith(".")
          and not part.endswith(".lock") for part in name.split("/")), "invalid tag name")
    ref = "refs/tags/" + name
    path = home
    for part in ref.split("/"):
        path = path / part
        if not os.path.lexists(path):
            break
        if path != home / ref:
            directory(path)
    else:
        with regular(path).open("rb") as stream:
            raw = stream.read(128).removesuffix(b"\n")
        check(object_id(raw, len(pin)) == pin, "tag differs from retained pin")
        return

    packed = home / "packed-refs"
    check(os.path.lexists(packed), "missing tag")
    found = []
    with regular(packed).open("rb") as stream:
        contents = stream.read((16 << 20) + 1)
    check(len(contents) <= 16 << 20, "packed refs limit")
    for line in contents.split(b"\n"):
        oid, _, label = line.partition(b" ")
        if label == ref.encode():
            found.append(object_id(oid, len(pin)))
    check(found == [pin], "tag missing, ambiguous or different from retained pin")
