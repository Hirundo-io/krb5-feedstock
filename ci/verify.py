"""Authenticate the MIT distribution and compare it with the pinned recipe input."""

import hashlib
import io
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIGNER = "C4493CB739F4A89F9852CBC20CBA08575F8372DF"
MIT_SHA256 = "f5e132ab96875c4baeadaa14073ee90c10af30da69c1be931a19410fd47cd06d"
MIT_SHA512 = (
    "969021454c4bf0c0498dfe39741df95162df00245bffb60e48686f3ff49df634"
    "56639071b61e87fa8880aff706d63f21826cd71e51070b885152e985afce00e5"
)
GITHUB_SHA256 = "f48b5ca2dd6546c4feded574c960157d044e5f9f2cdddc9e4a773e24764c6c11"
SIGNATURE_SHA256 = "69194f2b357605f591851a257a67884acb3d6129aab89a1536d740b1fcb578d7"


def pinned(path: Path, digest: str) -> bytes:
    """Return the exact reviewed bytes or fail before parsing them."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return data


def require_signer(status: str) -> None:
    """Accept only the expected MIT primary signer on one valid signature."""
    records = [
        line.split() for line in status.splitlines() if line.startswith("[GNUPG:] ")
    ]
    invalid = {
        "BADSIG",
        "ERRSIG",
        "EXPSIG",
        "EXPKEYSIG",
        "REVKEYSIG",
        "KEYREVOKED",
        "KEYEXPIRED",
        "SIGEXPIRED",
        "FAILURE",
    }
    valid = [record for record in records if record[1] == "VALIDSIG"]
    if any(record[1] in invalid for record in records) or len(valid) != 1:
        raise ValueError("Expected one current MIT signature")
    if valid[0][2] != SIGNER or valid[0][-1] != SIGNER:
        raise ValueError("Unexpected MIT signing fingerprint")


def authenticate(release: bytes, key: Path) -> None:
    """Verify the signature over the original compressed bytes in an isolated keyring."""
    if len(release) != 8768200 or hashlib.sha512(release).hexdigest() != MIT_SHA512:
        raise ValueError("Original MIT release size or SHA-512 mismatch")
    signature = pinned(HERE / "krb5-1.22.4.tar.gz.asc", SIGNATURE_SHA256)
    with tempfile.TemporaryDirectory() as home:
        path = Path(home) / "release.asc"
        path.write_bytes(signature)
        command = [
            "gpg",
            "--no-options",
            "--batch",
            "--homedir",
            home,
            "--no-auto-key-retrieve",
            "--no-autostart",
        ]
        subprocess.run(
            [*command, "--import"], input=key.read_bytes(), check=True, timeout=30
        )
        status = subprocess.check_output(
            [*command, "--status-fd=1", "--verify", str(path), "-"],
            input=release,
            timeout=60,
        )
        require_signer(status.decode("utf-8", errors="replace"))


def sources(archive: bytes) -> dict[str, bytes]:
    """Hash each source file, without extracting anything to disk."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        for entry in package:
            name = entry.name.partition("/")[2]
            if entry.isdir() or not name.startswith("src/"):
                continue
            if not entry.isfile() or name in files:
                raise ValueError(f"Review unusual release entry {name}")
            files[name] = hashlib.sha256(package.extractfile(entry).read()).digest()
    return files


def compare(release: dict[str, bytes], checkout: dict[str, bytes]) -> None:
    """Require every GitHub src/ file in the authenticated MIT distribution."""
    required = {
        "src/plugins/tls/k5tls/openssl.c",
        "src/lib/rpc/Makefile.in",
        "src/kadmin/server/ipropd_svc.c",
    }
    if not required.issubset(checkout):
        raise ValueError("Missing expected Kerberos sources")
    changed = sorted(
        name for name, digest in checkout.items() if release.get(name) != digest
    )
    if changed:
        raise ValueError(f"Missing or differing GitHub source files {changed}")


def verify_mkrel(release: bytes, checkout: bytes) -> None:
    """Reconstruct the 1.22.4 release stamp, then compare every signed source."""
    published = sources(release)
    expected = sources(checkout)
    if len(expected) != 2454 or len(published) != 2456:
        raise ValueError("Unexpected source inventory")
    with tarfile.open(fileobj=io.BytesIO(checkout), mode="r:gz") as tar:
        header = tar.extractfile("krb5-krb5-1.22.4-final/src/patchlevel.h").read()
    # MIT src/util/mkrel lines 134–138 stamp the release date, and line 167 runs autoreconf.
    placeholder = b"/* #undef KRB5_RELDATE */"
    if header.count(placeholder) != 1:
        raise ValueError("Unexpected release stamp")
    stamped = header.replace(placeholder, b'#define KRB5_RELDATE "20261214"')
    expected["src/patchlevel.h"] = hashlib.sha256(stamped).digest()
    generated = {
        "src/configure": "f7965c26e72d63da5db0761bf370501f12ec2cadc70f88f3ccb679406b613632",
        "src/include/autoconf.h.in": "880293c6f4e6e23a928d9884ae4f15868b0fcdea76b88320ae35979708d8ee7d",
    }
    if published.keys() - expected.keys() != generated.keys():
        raise ValueError("Unexpected generated source files")
    for name, digest in generated.items():
        expected[name] = bytes.fromhex(digest)
    compare(published, expected)
    print(
        "Verified all 2456 signed src/ entries, including the release stamp and generated files"
    )


def verify(directory: Path) -> None:
    """Require both release authentication and source agreement before building."""
    for row in (HERE / "source.sha256").read_text().splitlines():
        digest, name = row.split("  ", 1)
        pinned(HERE.parent / name, digest)
    release = pinned(directory / "krb5-1.22.4.tar.gz", MIT_SHA256)
    archive = pinned(directory / "krb5-1.22.4-final.tar.gz", GITHUB_SHA256)
    authenticate(release, directory / "mit-release-key.asc")
    verify_mkrel(release, archive)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 ci/verify.py INPUT_DIRECTORY")
    verify(Path(sys.argv[1]))
