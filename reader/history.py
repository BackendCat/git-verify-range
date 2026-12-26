"""Read Git's raw headers before matching any signature against a message."""

from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
import re

from .signatures import Evidence, inspect
from .store import Incomplete, MAX_NODES, MAX_EDGES, check, object_id

COMMIT = b"commit"
TAG = b"tag"
SIGNATURE = {40: b"gpgsig", 64: b"gpgsig-sha256"}
MAX_HEADER = 1 << 20


@dataclass(slots=True)
class Commit:
    tree: str
    parents: list[str]
    evidence: Evidence
    bot: bool = False


@dataclass(slots=True)
class Tag:
    target: str
    kind: bytes
    evidence: Evidence


class History:
    def __init__(self, store, base, tip):
        self.commits = {}
        self.tags = {}
        self.store = store
        self.base = self.peel(base)
        self.tip = self.peel(tip)
        pending = [self.base, self.tip]
        done = set()
        edges = 0
        while pending:
            oid = pending.pop()
            if oid in done:
                continue
            node = self.fetch(oid)
            check(isinstance(node, Commit), f"parent is a tag {oid}")
            done.add(oid)
            edges += len(node.parents)
            check(edges <= MAX_EDGES, "parent edge limit")
            pending.extend(node.parents)
        self.index()

    def fetch(self, oid):
        if oid in self.tags:
            return self.tags[oid]
        if oid in self.commits:
            return self.commits[oid]
        check(len(self.tags) + len(self.commits) < MAX_NODES, "object count limit")
        kind, body = self.store.read(oid)
        try:
            if kind == TAG:
                node = tag(body, len(oid))
                self.tags[oid] = node
            else:
                node = commit(body, len(oid))
                self.commits[oid] = node
        except Incomplete as exc:
            raise Incomplete(f"{oid} - {exc}") from exc
        return node

    def peel(self, oid):
        seen = set()
        expected = None
        while True:
            check(oid not in seen and len(seen) <= 64, "tag cycle or depth limit")
            seen.add(oid)
            node = self.fetch(oid)
            kind = TAG if isinstance(node, Tag) else COMMIT
            check(expected in (None, kind), f"wrong tag target type {oid}")
            if kind == COMMIT:
                return oid
            oid, expected = node.target, node.kind

    def index(self):
        try:
            order = TopologicalSorter({oid: node.parents for oid, node in self.commits.items()})
            self.ids = list(reversed(list(order.static_order())))
        except CycleError as exc:
            raise Incomplete("commit cycle") from exc
        self.positions = {oid: i for i, oid in enumerate(self.ids)}
        check(len(self.positions) == len(self.ids) == len(self.commits), "incomplete ID table")
        self.children = [[] for _ in self.ids]
        for child, oid in enumerate(self.ids):
            for parent in self.commits[oid].parents:
                position = self.positions[parent]
                check(child < position, "invalid parent order")
                self.children[position].append(child)


def commit(body, width):
    header, message = split(body)
    blocks = re.split(rb"\n(?! )", header)
    fields = []
    for block in blocks:
        name, space, value = block.partition(b" ")
        check(space and re.fullmatch(rb"[A-Za-z0-9-]+", name), "invalid header")
        fields.append((name, value))

    check(fields[0][0] == b"tree", "missing tree")
    tree = object_id(fields[0][1], width)
    parents = []
    i = 1
    while i < len(fields) and fields[i][0] == b"parent":
        parents.append(object_id(fields[i][1], width))
        i += 1
    check(i + 1 < len(fields) and fields[i][0] == b"author" and fields[i + 1][0] == b"committer",
          "missing identity headers")
    for _, identity in fields[i:i+2]:
        check(identity and b"\n" not in identity, "malformed identity header")

    bot = any(label in fields[i][1].lower() for label in (b"[bot]", b"dependabot", b"renovate"))
    armor = None
    for j in range(i + 2, len(fields)):
        name, value = fields[j]
        check(name not in (b"parent", b"tree", b"author", b"committer"), "misplaced header")
        if name in SIGNATURE.values():
            check(name == SIGNATURE[width] and armor is None, "ambiguous signature headers")
            armor = value.replace(b"\n ", b"\n")
            signature_at = j
    if armor is None:
        return Commit(tree, parents, Evidence(), bot)
    del blocks[signature_at]
    payload = b"\n".join(blocks) + b"\n\n" + message
    return Commit(tree, parents, inspect(armor, payload), bot)


def tag(body, width):
    header, message = split(body)
    lines = header.split(b"\n")
    check(len(lines) >= 3 and lines[0].startswith(b"object ") and
          lines[1] in (b"type commit", b"type tag") and lines[2].startswith(b"tag ") and
          lines[2][4:] and all(line.startswith(b"tagger ") for line in lines[3:]) and
          len(lines) <= 4, "invalid tag headers")
    target = object_id(lines[0][7:], width)
    start = re.search(rb"(?m)^-----BEGIN (?:SSH SIGNATURE|PGP SIGNATURE|SIGNED MESSAGE)-----", message)
    evidence = Evidence()
    if start:
        offset = len(header) + 2 + start.start()
        evidence = inspect(body[offset:], body[:offset])
    return Tag(target, lines[1][5:], evidence)


def split(body):
    header, sep, message = body.partition(b"\n\n")
    check(sep and len(header) <= MAX_HEADER and b"\0" not in body and b"\r" not in header,
          "incomplete or malformed object")
    return header, message
