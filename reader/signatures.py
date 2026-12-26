"""Git SSHSIG v1 framing per OpenSSH PROTOCOL.sshsig. Ratchet checks the signature."""

from base64 import b64decode, b64encode
from dataclasses import dataclass, replace
from enum import StrEnum
from hashlib import sha256
from struct import pack, unpack
import re

from .store import Incomplete, check, regular

ED = b"ssh-ed25519"
BEGIN = b"-----BEGIN SSH SIGNATURE-----"
END = b"-----END SSH SIGNATURE-----"
MAGIC = b"SSHSIG"
DIGESTS = (b"sha256", b"sha512")
MAX_POLICY = 1 << 20


class Status(StrEnum):
    UNSIGNED = "unsigned"
    INVALID = "invalid"
    UNSUPPORTED = "unsupported"
    UNLISTED = "unlisted"
    ALLOWED = "allowed"


@dataclass(frozen=True, slots=True)
class Evidence:
    algorithm: str = "none"
    refusal: Status | None = Status.UNSIGNED
    fingerprint: str | None = None
    key: bytes = b""
    signature: bytes = b""
    wide: bool = False
    payload: bytes = b""

    armor: bytes = b""

    def wire(self):
        header = field(self.armor)
        if self.algorithm == "openpgp":
            return header + word(2) + field(self.payload)
        if self.refusal:
            return header + word(0)
        return header + word(1) + self.key + self.signature + word(self.wide)

    def describe(self, policy, valid, listed):
        check(listed == (self.key in policy), "key membership disagreement")
        check(not valid or not self.refusal, "unexpected verifier response")
        state = self.refusal or Status.INVALID
        if valid:
            state = Status.ALLOWED if listed else Status.UNLISTED
        return dict(status=state, algorithm=self.algorithm, fingerprint=self.fingerprint,
                    principals=policy.get(self.key, []) if valid else [], valid=valid,
                    allowed=valid and listed)


def load_policy(path):
    with regular(path).open("rb") as stream:
        raw = stream.read(MAX_POLICY + 1)
    check(len(raw) <= MAX_POLICY, "signer file size limit")
    keys = {}
    for line_number, line in enumerate(raw.split(b"\n"), 1):
        line = line.strip(b" \t\r")
        if not line or line.startswith(b"#"):
            continue
        try:
            principals, key = policy_line(line)
            check(key not in keys, "duplicate public key")
            keys[key] = principals
        except ValueError as exc:
            raise Incomplete(f"invalid signer line {line_number}") from exc
        except Incomplete as exc:
            raise Incomplete(f"signer line {line_number} - {exc}") from exc
    check(keys, "empty signer file")
    return keys, sha256(raw).hexdigest(), raw


def policy_line(line):
    parts = re.split(rb"[ \t]+", line, maxsplit=4)
    names = parts.pop(0).split(b",")
    check(all(re.fullmatch(rb"[A-Za-z0-9_.@+*=-]+", name) for name in names),
          "unsupported principal")
    if parts and parts[0] == b'namespaces="git"':
        parts.pop(0)
    check(len(parts) >= 2 and parts[0] == ED, 'expected ssh-ed25519 with optional namespaces="git"')
    key = Frame(decode(parts[1]))
    check(key.take() == ED, "key type mismatch")
    public = key.take()
    check(len(public) == 32 and key.done(), "invalid public key")
    return [name.decode("ascii") for name in names], public


def inspect(armor, payload):
    if armor is None:
        return Evidence()
    return replace(classify(armor), armor=armor,
                   payload=payload if armor.startswith(b"-----BEGIN PGP ") else b"")


def classify(armor):
    if armor.startswith(b"-----BEGIN PGP "):
        return Evidence("openpgp", Status.UNSUPPORTED)
    if armor.startswith(b"-----BEGIN SIGNED MESSAGE-----"):
        return Evidence("x509", Status.UNSUPPORTED)
    if not armor.startswith(BEGIN):
        return Evidence("unknown", Status.INVALID)
    try:
        return ssh(armor)
    except ValueError:
        return Evidence("ssh", Status.INVALID)


def ssh(armor):
    lines = armor.removesuffix(b"\n").split(b"\n")
    expect(len(armor) <= 64 * 1024 and lines[0] == BEGIN and lines[-1] == END)
    raw = decode(b"".join(lines[1:-1]))
    expect(raw.startswith(MAGIC + word(1)))
    outer = Frame(raw[10:])
    blob = outer.take()
    fingerprint = "SHA256:" + b64encode(sha256(blob).digest()).rstrip(b"=").decode()
    key = Frame(blob)
    algorithm = key.take()
    if algorithm != ED:
        expect(re.fullmatch(rb"[a-zA-Z0-9@._+-]{1,80}", algorithm))
        return Evidence(algorithm.decode(), Status.UNSUPPORTED, fingerprint)

    public = key.take()
    expect(len(public) == 32 and key.done())
    namespace, reserved, digest = outer.take(), outer.take(), outer.take()
    expect(namespace == b"git" and not reserved and digest in DIGESTS)
    signed = Frame(outer.take())
    expect(outer.done() and signed.take() == ED)
    signature = signed.take()
    expect(len(signature) == 64 and signed.done())

    return Evidence(ED.decode(), None, fingerprint, public, signature, digest == b"sha512")


def word(n):
    return pack(">I", n)


def field(value):
    return word(len(value)) + value


def decode(encoded):
    raw = b64decode(encoded, validate=True)
    expect(b64encode(raw) == encoded)
    return raw


def expect(ok):
    if not ok:
        raise ValueError("invalid SSH frame")


class Frame:
    def __init__(self, raw):
        self.raw = raw

    def take(self):
        expect(len(self.raw) >= 4)
        end = 4 + unpack(">I", self.raw[:4])[0]
        expect(end <= len(self.raw))
        value, self.raw = self.raw[4:end], self.raw[end:]
        return value

    def done(self):
        return not self.raw
