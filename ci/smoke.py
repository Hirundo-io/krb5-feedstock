"""Exercise native clients and compare Kerberos library ABI to the previous release."""

import ctypes
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from conda_package_handling.api import extract

if not __debug__:
    raise RuntimeError("Run without Python optimization")

target = sys.argv[1]
linux = target == "linux-aarch64"
assert linux or target == "osx-arm64"
prefix = Path("runtime").resolve()
folder = Path("downloads").resolve()
folder.mkdir()
(package,) = (Path("build") / target).glob("krb5-1.22.4-*_0.conda")
digest = hashlib.sha256(package.read_bytes()).hexdigest()
archives = [package.resolve()]
expected = {digest}
for line in (Path(target) / "runtime.txt").read_text().splitlines():
    url, sha = line.split("#")
    assert url.startswith("https://conda.anaconda.org/conda-forge/")
    archive = folder / Path(url).name
    subprocess.run(
        ["curl", "-fsS", "--retry", "2", "--max-time", "90", "-o", archive, url],
        check=True,
    )
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == sha
    if archive.name.startswith("krb5-1.22.3-"):
        extract(str(archive), dest_dir=str(Path("baseline").resolve()))
    else:
        archives.append(archive)
        expected.add(sha)

spec = Path("explicit.txt")
spec.write_text("@EXPLICIT\n" + "".join(p.as_uri() + "\n" for p in archives))
subprocess.run(
    ["conda", "create", "--offline", "-y", "-p", prefix, "--file", spec], check=True
)
installed = [json.loads(p.read_text()) for p in (prefix / "conda-meta").glob("*.json")]
assert len(installed) == len(expected) and {p["sha256"] for p in installed} == expected


def run(*cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)


def abi(path):
    if linux:
        assert "AArch64" in run("readelf", "-h", path)
        assert f"Library soname: [{path.name}]" in run("readelf", "-d", path)
        dyn = run("readelf", "-W", "--dyn-syms", path)
        latest = max(
            tuple(map(int, v.split("."))) for v in re.findall(r"@GLIBC_([0-9.]+)", dyn)
        )
        assert latest <= (2, 17)
        rows = [line.split() for line in dyn.splitlines()]
        return {
            row[7]
            for row in rows
            if len(row) >= 8 and row[6] != "UND" and row[4] in ("GLOBAL", "WEAK")
        }
    assert run("lipo", "-archs", path).strip() == "arm64"
    assert (
        run("otool", "-D", path).splitlines()[1].strip()
        == "@rpath/" + path.resolve().name
    )
    commands = run("otool", "-l", path)
    assert re.search(r"\bminos 11\.0(?:\.0)?\s", commands)
    print(run("otool", "-L", path))
    return set(run("nm", "-gUj", path).splitlines())


for name, major in [
    ("krb5", 3),
    ("gssapi_krb5", 2),
    ("k5crypto", 3),
    ("krb5support", 0 if linux else 1),
]:
    filename = f"lib{name}.so.{major}" if linux else f"lib{name}.{major}.dylib"
    baseline = abi(Path("baseline/lib") / filename)
    current = prefix / "lib" / filename
    assert baseline and baseline == abi(current), filename
    ctypes.CDLL(str(current))
    print(filename, len(baseline), "matching exports")
libcurl = ctypes.CDLL(
    str(prefix / "lib" / ("libcurl.so" if linux else "libcurl.dylib"))
)
libcurl.curl_version.restype = ctypes.c_char_p
version = libcurl.curl_version().decode()
print(version)
assert "libcurl/8.24.0" in version and "OpenSSL/3.5.10" in version
ssh = run(prefix / "bin/ssh", "-V")
print(ssh)
assert "OpenSSH_10.6p2" in ssh
assert "1.22.4" in run("bash", prefix / "bin/krb5-config", "--version")
result = Path("result")
result.mkdir()
shutil.copyfile(package, result / package.name)
(result / "SHA256SUMS").write_text(f"{digest}  {package.name}\n")
print(package.name, digest)
