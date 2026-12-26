"""Transport from the immutable object table to the Rattle worker."""

from pathlib import Path
import subprocess

from .signatures import word
from .store import CLEAN, Incomplete, check

WORKER = Path(__file__).resolve().parents[1] / ".cache" / "judge"


def review(history, policy, waive):
    request = encode(history, policy, waive)
    process = subprocess.run([WORKER], input=request, capture_output=True,
                             timeout=240, cwd="/", env=CLEAN)
    check(process.returncode == 0, "Rattle worker failed")
    try:
        return decode(process.stdout, history, policy, waive)
    except (ValueError, IndexError, KeyError, StopIteration) as exc:
        raise Incomplete("malformed worker response") from exc


def encode(history, policy, waive):
    positions = history.positions
    packet = bytearray(word(0x47520001))
    for n in (len(positions), positions[history.base], positions[history.tip], waive, len(policy)):
        packet.extend(word(n))
    for key in policy:
        packet.extend(key)
    for links in history.children:
        packet.extend(word(len(links)))
        for child in links:
            packet.extend(word(child))
    for oid in history.ids:
        packet.extend(history.commits[oid].evidence.wire())
    packet.extend(word(len(history.tags)))
    for tag in history.tags.values():
        packet.extend(tag.evidence.wire())
    return packet


def decode(response, history, policy, waive):
    lines = iter(response.splitlines())
    label, count, ancestry, verdict = next(lines).split()
    check(label == b"range" and 0 <= int(count) <= len(history.ids), "wrong range header")
    ancestor, approved = flag(ancestry), flag(verdict)
    commits = []
    previous = -1
    for _ in range(int(count)):
        label, position, valid, listed = next(lines).split()
        index = int(position)
        check(label == b"commit" and previous < index < len(history.ids), "invalid report position")
        previous = index
        oid = history.ids[index]
        node = history.commits[oid]
        signed = node.evidence.describe(policy, flag(valid), flag(listed))
        commits.append(dict(oid=oid, parents=node.parents, **signed))

    tags = []
    for i, (oid, tag) in enumerate(history.tags.items()):
        label, position, valid, listed = next(lines).split()
        check(label == b"tag" and int(position) == i, "invalid tag position")
        signed = tag.evidence.describe(policy, flag(valid), flag(listed))
        tags.append(dict(oid=oid, target=tag.target, **signed))
    check(next(lines) == b"end" and next(lines, None) is None, "invalid worker trailer")
    check(approved == ((waive or ancestor) and all(row["allowed"] for row in commits)),
          "worker verdict disagrees with evidence")
    return dict(approved=approved, ancestor=ancestor, allow_non_ancestor=waive,
                base=history.base, tip=history.tip, commits=commits, tags=tags)


def flag(value):
    return {b"true": True, b"false": False}[value]
