"""Optional offline evidence from GnuPG. Pin primary keys outside the repository."""

from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

from .store import CLEAN, check, regular

LIMIT = 16 << 20
WEB = frozenset(("5DE3E0509C47EA3CF04A42D34AEE18F83AFDEB23",
                 "968479A1AFF927E37D1A566BB5690EEEBB952194"))
FINGERPRINT = re.compile(rb"[0-9A-F]{40}")
SAFE = {b"NEWSIG", b"KEY_CONSIDERED", b"SIG_ID", b"GOODSIG", b"VALIDSIG",
        b"TRUST_UNDEFINED", b"TRUST_FULLY", b"TRUST_ULTIMATE", b"TRUST_MARGINAL"}


def policy(path, pins):
    if not pins and path is None:
        return None
    check(path and pins, "supply both --openpgp-keyring and --openpgp-signer")
    fingerprints = sorted(set(pin.upper() for pin in pins))
    for pin in fingerprints:
        check(pin.isascii() and FINGERPRINT.fullmatch(pin.encode()), "need full v4 primary fingerprint")
        check(pin not in WEB, "GitHub web keys cannot be release signers")
    with regular(path).open("rb") as stream:
        ring = stream.read(LIMIT + 1)
    check(0 < len(ring) <= LIMIT, "invalid keyring size")
    return ring, dict(keyring_sha256=sha256(ring).hexdigest(), pins=fingerprints)


def verify(policy, evidence):
    ring, rules = policy
    rejected = dict(status="unverified", accepted=False)
    lines = evidence.armor.rstrip(b"\n").split(b"\n")
    if (lines.count(b"-----BEGIN PGP SIGNATURE-----") != 1
            or lines[0] != b"-----BEGIN PGP SIGNATURE-----" or lines[-1] != b"-----END PGP SIGNATURE-----"):
        return rejected
    with tempfile.TemporaryDirectory(prefix="gitrange-gpg-", dir="/tmp") as home:
        keys = Path(home) / "release.gpg"
        signature = Path(home) / "signature.asc"
        keys.write_bytes(ring)
        signature.write_bytes(evidence.armor)
        command = ["/usr/bin/gpg", "--no-options", "--homedir", home, "--batch", "--no-tty",
                   "--no-autostart", "--no-auto-key-retrieve", "--auto-key-locate", "clear",
                   "--no-default-keyring", "--keyring", keys, "--status-fd=1", "--verify", signature, "-"]
        result = subprocess.run(command, input=evidence.payload, capture_output=True, timeout=15,
                                cwd=home, env=dict(CLEAN, HOME=home))
    check(result.returncode >= 0, "GnuPG interrupted")
    if result.returncode != 0:
        return rejected
    return status(result.stdout, rules["pins"]) or rejected


def status(output, pins):
    # doc/DETAILS. Ignore the human description of the signer on GOODSIG.
    records = [line.split() for line in output.splitlines()]
    if any(len(r) < 2 or r[0] != b"[GNUPG:]" or r[1] not in SAFE for r in records):
        return None
    if [r[1] for r in records if r[1] in (b"NEWSIG", b"GOODSIG", b"VALIDSIG")] != [
            b"NEWSIG", b"GOODSIG", b"VALIDSIG"]:
        return None
    valid = next(r for r in records if r[1] == b"VALIDSIG")
    if (len(valid) != 12 or valid[6] != b"4" or valid[9] not in (b"8", b"9", b"10")
            or valid[10] != b"00" or not all(FINGERPRINT.fullmatch(k) for k in (valid[2], valid[11]))):
        return None
    signer, primary = valid[2].decode(), valid[11].decode()
    accepted = primary in pins and primary not in WEB and signer not in WEB
    return dict(status="pinned" if accepted else "unlisted", signer=signer, primary=primary,
                accepted=accepted)
