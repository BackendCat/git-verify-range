"""Check the availability of local source objects without checking out files."""

from .store import check

TREE = b"tree"
BLOB = b"blob"
MAX_CONTENT_OBJECTS = 1_000_000
MAX_ENTRIES = 4_000_000


def verify_contents(history):
    store = history.store
    types = {}
    pending = []
    gitlinks = set()
    entries = 0

    def require(oid, kind):
        if oid in types:
            check(types[oid] == kind, f"conflicting object types {oid}")
            return
        check(len(types) < MAX_CONTENT_OBJECTS, "content object count limit")
        types[oid] = kind
        pending.append(oid)

    for commit in history.commits.values():
        require(commit.tree, TREE)
    while pending:
        oid = pending.pop()
        kind, data = store.read(oid, types[oid])
        if kind == TREE:
            for target, expected in children(data, store.width // 2):
                entries += 1
                check(entries <= MAX_ENTRIES, "tree entry limit")
                if expected is None:
                    gitlinks.add(target)
                else:
                    require(target, expected)

    trees = sum(kind == TREE for kind in types.values())
    return dict(trees=trees, blobs=len(types) - trees, bytes=store.contents,
                external_gitlinks=sorted(gitlinks))


def children(data, width):
    offset = 0
    names = set()
    while offset < len(data):
        end = data.find(b"\0", offset)
        check(end > offset and end + 1 + width <= len(data), "truncated tree entry")
        mode, _, name = data[offset:end].partition(b" ")
        check(name and name not in (b".", b"..") and b"/" not in name and name not in names,
              "ambiguous tree path")
        names.add(name)
        offset = end + 1 + width
        target = data[end + 1:offset].hex()
        check(target.strip("0"), "null tree entry")
        if mode == b"160000":
            yield target, None
        elif mode == b"40000":
            yield target, TREE
        else:
            check(mode in (b"100644", b"100755", b"120000"), "unsupported tree mode")
            yield target, BLOB
