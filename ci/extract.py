import hashlib
import io
import tarfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
outer = Path("telemetry-2.4.19.tgz")
assert outer.stat().st_size == 834242798
with outer.open("rb") as stream:
    assert (
        hashlib.file_digest(stream, "sha256").hexdigest()
        == "8373a5e04a47a3e7932862aec810321d793f907d2efd432179e91d5122ec64d8"
    )
with tarfile.open(outer, mode="r|gz") as archive:
    for m in archive:
        if m.name == "packages/krb5.tgz":
            assert m.isfile() and 8000000 < m.size < 10000000
            payload = archive.extractfile(m).read()
            assert (
                hashlib.sha256(payload).hexdigest()
                == "9e7b1c94ba717a6b69ed44009628bf1f4ac5d1277ec50fb8cd18da7adc9cf2b6"
            )
            print("krb5.tgz", len(payload), hashlib.sha256(payload).hexdigest())
            break
    else:
        raise ValueError("No Kerberos package")
with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as inner:
    print([m.name for m in inner][:12])
    matching = [
        m for m in inner if m.name.rstrip("/").split("/")[-1] == "krb5-1.22.4.tar.gz"
    ]
    (m,) = matching
    assert m.isfile() and m.size == 8768200
    source = inner.extractfile(m).read()
    sha = hashlib.sha256(source).hexdigest()
    sha512 = hashlib.sha512(source).hexdigest()
    assert sha == "f5e132ab96875c4baeadaa14073ee90c10af30da69c1be931a19410fd47cd06d"
    assert (
        sha512
        == "969021454c4bf0c0498dfe39741df95162df00245bffb60e48686f3ff49df63456639071b61e87fa8880aff706d63f21826cd71e51070b885152e985afce00e5"
    )
    Path("inputs").mkdir(exist_ok=True)
    dest = Path("inputs/krb5-1.22.4.tar.gz")
    if dest.exists():
        assert dest.read_bytes() == source
    else:
        dest.write_bytes(source)
    print(m.name, len(source), sha, sha512)
