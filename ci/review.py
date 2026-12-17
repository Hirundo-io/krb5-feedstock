"""Verify the native runtime archives and generate downstream release metadata."""

import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

if not __debug__:
    raise RuntimeError()
target = sys.argv[1]
job = {"linux-aarch64": "154300455183", "osx-arm64": "154300455663"}[target]
run = "50051977305"
commit = "9d27d31276678500a620576295d7743c4142f7d9"
assert target in ("linux-aarch64", "osx-arm64")
src = Path(".")
out = Path("candidate") / target


def sha(data):
    return hashlib.sha256(data).hexdigest()


def part(z, name):
    return tarfile.open(
        fileobj=io.BytesIO(
            subprocess.check_output(["zstd", "-dcq"], input=z.read(name))
        )
    )


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


(pkg,) = out.glob("krb5-1.22.4-*_0.conda")
digest = sha(pkg.read_bytes())
assert (out / "SHA256SUMS").read_text() == f"{digest}  {pkg.name}\n"
url, previous_hash = next(
    line.split("#")
    for line in (src / target / "runtime.txt").read_text().splitlines()
    if "/krb5-1.22.3-" in line
)
assert url.startswith(
    "https://conda.anaconda.org/conda-forge/" + target + "/krb5-1.22.3-"
)
old = Path(url.split("/")[-1])
subprocess.run(
    ["curl", "-fsS", "--retry", "2", "--max-time", "45", "-o", old, url], check=True
)
assert sha(old.read_bytes()) == previous_hash
for p in (old, pkg):
    with (
        zipfile.ZipFile(p) as z,
        part(z, "info-" + p.stem + ".tar.zst") as info,
        part(z, "pkg-" + p.stem + ".tar.zst") as archive,
    ):
        assert z.testzip() is None
        assert set(z.namelist()) == {
            "metadata.json",
            "info-" + p.stem + ".tar.zst",
            "pkg-" + p.stem + ".tar.zst",
        }

        def read(name):
            return info.extractfile("info/" + name).read()

        index = json.loads(read("index.json"))
        if p == old:
            old_index = index
            continue
        assert (
            index["name"] == "krb5"
            and index["version"] == "1.22.4"
            and index["subdir"] == target
            and index["build_number"] == 0
        )
        assert (
            index["build"] in p.name and "openssl >=3.5.10,<4.0a0" in index["depends"]
        )
        assert (
            "__glibc >=2.17,<3.0.a0" if target == "linux-aarch64" else "__osx >=11.0"
        ) in index["depends"]
        print(
            "Verified metadata",
            json.dumps(index, sort_keys=True),
            "versus",
            old_index["depends"],
        )
        rendered = read("recipe/meta.yaml")
        source = {
            "sha256": "f5e132ab96875c4baeadaa14073ee90c10af30da69c1be931a19410fd47cd06d",
            "url": "https://kerberos.org/dist/krb5/1.22/krb5-1.22.4.tar.gz",
        }
        assert (
            source["sha256"].encode() in rendered and source["url"].encode() in rendered
        )
        patch = "patches/0001-Use-X509_check_host-to-verify-KKDCP-server-cert.patch"
        assert patch.encode() in rendered
        source["patches"] = [patch]
        for name in ["meta.yaml", "build.sh", "build_static.sh", patch]:
            assert (
                read("recipe/" + name + (".template" if name == "meta.yaml" else ""))
                == (src / "recipe" / name).read_bytes()
            )
        variant = json.loads(read("hash_input.json"))
        assert variant["openssl"] == "3.5" and variant["c_stdlib_version"] == (
            "2.17" if target == "linux-aarch64" else "11.0"
        )
        assert json.loads(read("run_exports.json")) == {
            "weak": ["krb5 >=1.22.4,<1.23.0a0"]
        }
        assert read("licenses/doc/notice.rst")
        paths = json.loads(read("paths.json"))["paths"]
        records = {r["_path"]: r for r in paths}
        assert len(records) == len(paths)
        names = set()
        for tar in (archive, info):
            for e in tar:
                assert not e.name.startswith("/") and ".." not in Path(e.name).parts
                if e.isdir():
                    continue
                if e.issym():
                    assert not e.linkname.startswith("/")
                    data = e.linkname.encode()
                elif e.isfile():
                    data = tar.extractfile(e).read()
                else:
                    raise ValueError(e.name)
                if tar is archive:
                    names.add(e.name)
                    if e.isfile():
                        assert sha(data) == records[e.name]["sha256"], e.name
                assert not re.search(
                    rb"/workspace/|\.internal\b|localhost:\d+|127\.0\.0\.1:\d+|\.slack\.com|\.pkg\.dev|\bgh[pors]_|github_pat_|BEGIN [A-Z ]*PRIVATE KEY|GITHUB_TOKEN|AWS_ACCESS_KEY|\.anaconda\.org/t/",
                    data,
                    re.IGNORECASE,
                ), e.name
        assert names == records.keys()


def inputs(folder):
    records = json.loads((src / folder / "specs" / (target + ".json")).read_text())
    return [
        {
            **{k: r[k] for k in ("sha256", "timestamp")},
            "url": "https://conda.anaconda.org/conda-forge/" + r["subdir"] + "/" + name,
        }
        for name, r in sorted(records.items())
    ]


repo = "https://github.com/Hirundo-io/krb5-feedstock"
record = {
    **index,
    "sha256": digest,
    "md5": hashlib.md5(pkg.read_bytes()).hexdigest(),
    "size": pkg.stat().st_size,
}
write(
    out / "repodata.json",
    {
        "info": {"subdir": target},
        "packages": {},
        "packages.conda": {pkg.name: record},
        "repodata_version": 1,
    },
)
write(
    out / "provenance.json",
    {
        "source": source,
        "mit_signer": "C4493CB739F4A89F9852CBC20CBA08575F8372DF",
        "detached_signature": source["url"] + ".asc",
        "signature_sha256": "69194f2b357605f591851a257a67884acb3d6129aab89a1536d740b1fcb578d7",
        "recipe": repo + "/tree/9dec16b58e678a0cca2ab001e1f0e3be95d21f27",
        "archive": pkg.name,
        "sha256": digest,
        "platform": target,
        "variant": variant,
        "build_tool": "conda-build 26.7.1",
        "input_cutoff_utc": "2026-12-10T11:46:00Z",
        "inputs": inputs(target),
        "builder_environment": inputs("tools"),
        "validation": repo + "/tree/" + commit,
        "job": repo + "/actions/runs/" + run + "/job/" + job,
    },
)
print("PASS", pkg.name, digest, len(names))
(out / "SHA256SUMS").unlink()
