"""Release signatures for the self-updater (Ed25519, pure Python, standard library only; RFC 8032).
The PRIVATE key lives only with whoever publishes releases, never in the repo and never on the laptop.
The laptop holds only the PUBLIC key in a local file (update_key.pub) that no update can write.
A release carries RELEASE.sig: the version and the SHA-256 of every installable file, signed.

Publisher commands (run from a checkout of the repo, the key file stays OUTSIDE the checkout):
  python -m fbshare.signing keygen KEYFILE        -> creates KEYFILE (private seed, hex), prints the PUBLIC key
  python -m fbshare.signing sign TREE KEYFILE     -> writes TREE/RELEASE.sig (run again after ANY file change)
  python -m fbshare.signing check TREE PUBKEY     -> verifies TREE/RELEASE.sig against the files in TREE"""
import hashlib
import json
import os
import re
import sys

# ---------------------------------------------------------------- Ed25519 (RFC 8032, section 6 reference algorithm)
_p = 2 ** 255 - 19
_q = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x):
    return pow(x, _p - 2, _p)


_d = -121665 * _inv(121666) % _p
_sqrt_m1 = pow(2, (_p - 1) // 4, _p)


def _add(P, Q):
    A, B = (P[1] - P[0]) * (Q[1] - Q[0]) % _p, (P[1] + P[0]) * (Q[1] + Q[0]) % _p
    C, D = 2 * P[3] * Q[3] * _d % _p, 2 * P[2] * Q[2] % _p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _p, G * H % _p, F * G % _p, E * H % _p)


def _mul(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _eq(P, Q):
    return (P[0] * Q[2] - Q[0] * P[2]) % _p == 0 and (P[1] * Q[2] - Q[1] * P[2]) % _p == 0


def _recover_x(y, sign):
    if y >= _p:
        return None
    x2 = (y * y - 1) * _inv(_d * y * y + 1) % _p
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_p + 3) // 8, _p)
    if (x * x - x2) % _p != 0:
        x = x * _sqrt_m1 % _p
    if (x * x - x2) % _p != 0:
        return None
    if (x & 1) != sign:
        x = _p - x
    return x


_gy = 4 * _inv(5) % _p
_gx = _recover_x(_gy, 0)
_G = (_gx, _gy, 1, _gx * _gy % _p)


def _compress(P):
    zi = _inv(P[2])
    x, y = P[0] * zi % _p, P[1] * zi % _p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _decompress(s):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, x * y % _p)


def _h512(m):
    return hashlib.sha512(m).digest()


def _hq(m):
    return int.from_bytes(_h512(m), "little") % _q


def _expand(seed):
    h = _h512(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public_key(seed):
    a, _ = _expand(seed)
    return _compress(_mul(a, _G))


def sign(seed, msg):
    a, prefix = _expand(seed)
    A = _compress(_mul(a, _G))
    r = _hq(prefix + msg)
    Rs = _compress(_mul(r, _G))
    h = _hq(Rs + A + msg)
    return Rs + int.to_bytes((r + h * a) % _q, 32, "little")


def verify(pub, msg, sig):
    """True only for a valid signature. Never raises."""
    try:
        if len(pub) != 32 or len(sig) != 64:
            return False
        A = _decompress(pub)
        R = _decompress(sig[:32])
        if A is None or R is None:
            return False
        s = int.from_bytes(sig[32:], "little")
        if s >= _q:
            return False
        h = _hq(sig[:32] + pub + msg)
        return _eq(_mul(s, _G), _add(R, _mul(h, A)))
    except Exception:
        return False


# ---------------------------------------------------------------- release manifest
SIG_NAME = "RELEASE.sig"
MAGIC = b"fbshare-release-v1\n"
HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


def message(version, files):
    """The exact bytes that are signed: version + {path: sha256} in a canonical form."""
    body = json.dumps({"version": version, "files": files}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return MAGIC + body.encode("ascii")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_files(tree):
    """{relative path: absolute path} of every file an update may install (same rule as the updater)."""
    from .updater import allowed
    out = {}
    for d, dirs, fs in os.walk(tree):
        dirs[:] = [x for x in dirs if x not in (".git", "__pycache__", ".update_backup")]
        for f in fs:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, tree).replace(os.sep, "/")
            if allowed(rel):
                out[rel] = p
    return out


def build_signature(tree, seed):
    files = {rel: sha256_file(p) for rel, p in sorted(tree_files(tree).items())}
    version = open(os.path.join(tree, "VERSION"), encoding="utf-8").read().strip()
    sig = sign(seed, message(version, files))
    return {"alg": "ed25519", "version": version, "files": files, "sig": sig.hex()}


def check_release(sig_bytes, file_paths, pub_hex, want_version):
    """Raises ValueError with a plain reason unless: the signature is valid for this key, the signed version equals want_version,
    and the files about to be installed are EXACTLY the signed set with the signed hashes."""
    if not HEX64.match(pub_hex or ""):
        raise ValueError("verification key is missing or not 64 hex characters")
    try:
        doc = json.loads(sig_bytes.decode("utf-8"))
        version, files, sig = doc["version"], doc["files"], bytes.fromhex(doc["sig"])
        if doc.get("alg") != "ed25519" or not isinstance(files, dict) or not isinstance(version, str):
            raise ValueError
        files = {str(k): str(v) for k, v in files.items()}
    except Exception:
        raise ValueError("RELEASE.sig is missing or unreadable")
    if not verify(bytes.fromhex(pub_hex), message(version, files), sig):
        raise ValueError("signature does not match the verification key")
    if version != want_version:
        raise ValueError("signed version %s is not the version being installed (%s)" % (version, want_version))
    if set(files) != set(file_paths):
        extra, missing = sorted(set(file_paths) - set(files)), sorted(set(files) - set(file_paths))
        raise ValueError("files differ from the signed list (unsigned: %s; missing: %s)" % (extra[:3], missing[:3]))
    for rel, p in file_paths.items():
        if sha256_file(p) != files[rel]:
            raise ValueError("file %s does not match its signed hash" % rel)


KEY_FILE = "update_key.pub"


def load_pubkey(root):
    try:
        v = open(os.path.join(root, KEY_FILE), encoding="utf-8").read().strip()
    except OSError:
        return None
    return v.lower() if HEX64.match(v) else None


# ---------------------------------------------------------------- publisher CLI
def _inside(path, tree):
    path, tree = os.path.realpath(path), os.path.realpath(tree)
    return path == tree or path.startswith(tree + os.sep)


def main(argv):
    if len(argv) == 2 and argv[0] == "keygen":
        keyfile = argv[1]
        d = os.path.dirname(os.path.abspath(keyfile))
        probe = d
        while probe and probe != os.path.dirname(probe):
            if os.path.exists(os.path.join(probe, ".git")):
                print("REFUSED: put the private key OUTSIDE any git checkout (found .git in %s)" % probe)
                return 2
            probe = os.path.dirname(probe)
        seed = os.urandom(32)
        try:
            fd = os.open(keyfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            print("REFUSED: %s already exists (a signing key is never overwritten)" % keyfile)
            return 2
        with os.fdopen(fd, "w") as f:
            f.write(seed.hex() + "\n")
        print("private key written to", keyfile, "(keep it secret and backed up; never commit or paste it)")
        print("PUBLIC key (safe to share):", public_key(seed).hex())
        return 0
    if len(argv) == 3 and argv[0] == "sign":
        tree, keyfile = argv[1], argv[2]
        if _inside(keyfile, tree):
            print("REFUSED: the private key must not be inside the repo tree")
            return 2
        seed = bytes.fromhex(open(keyfile).read().strip())
        doc = build_signature(tree, seed)
        with open(os.path.join(tree, SIG_NAME), "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1, sort_keys=True)
            f.write("\n")
        check_release(json.dumps(doc).encode(), tree_files(tree), public_key(seed).hex(), doc["version"])
        print("signed version %s, %d files -> %s/%s" % (doc["version"], len(doc["files"]), tree, SIG_NAME))
        return 0
    if len(argv) == 3 and argv[0] == "check":
        tree, pub = argv[1], argv[2]
        try:
            check_release(open(os.path.join(tree, SIG_NAME), "rb").read(), tree_files(tree), pub,
                          open(os.path.join(tree, "VERSION"), encoding="utf-8").read().strip())
        except (ValueError, OSError) as e:
            print("NOT OK:", e)
            return 1
        print("OK: signature, version and every file match")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
