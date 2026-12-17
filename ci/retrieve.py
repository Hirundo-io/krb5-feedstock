"""Check authenticated workflow metadata and both archive digests before extraction."""

import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
commit = "9d27d31276678500a620576295d7743c4142f7d9"
run_id = 50051977305


def api(path):
    return subprocess.check_output(
        ["gh", "api", "repos/Hirundo-io/krb5-feedstock/actions/" + path], timeout=60
    )


run = json.loads(api(f"runs/{run_id}"))
assert run["head_sha"] == commit and run["event"] == "push" and run["run_attempt"] == 1
assert (
    run["head_branch"] == "validate-krb5-1.22.4-arm" and run["conclusion"] == "success"
)
for target, image, job_id, artifact_id, zip_hash, package, package_hash in [
    (
        "linux-aarch64",
        "ubuntu-24.04-arm",
        154300455183,
        17115963269,
        "a727da0e59804e51888ad1abf4868e37f48602659ddb0e0aaa5213fd2657d9be",
        "krb5-1.22.4-h21943a6_0.conda",
        "be8f653212a49923a4becbc6a4b95a377c54b1b230bec4b2318cd04403ba9c26",
    ),
    (
        "osx-arm64",
        "macos-15",
        154300455663,
        17114264514,
        "ec63ff088cd45d34bc96073f087552540bd99412361a67f5c6d3a07f167967ce",
        "krb5-1.22.4-h96f56ce_0.conda",
        "0a28faa9e72b1c29c5aa9d14e253d5f9ead07f12d56abbca182b37e16ff00f11",
    ),
]:
    job = json.loads(api(f"jobs/{job_id}"))
    assert (
        job["head_sha"] == commit
        and job["run_id"] == run_id
        and job["conclusion"] == "success"
    )
    assert job["name"] == f"build ({image})" and job["runner_name"].startswith(
        "GitHub Actions "
    )
    artifact = json.loads(api(f"artifacts/{artifact_id}"))
    assert (
        artifact["workflow_run"]["head_sha"] == commit
        and artifact["workflow_run"]["id"] == run_id
    )
    assert not artifact["expired"] and artifact["name"] == "validated-krb5-" + image
    assert (
        artifact["digest"] == "sha256:" + zip_hash
        and artifact["size_in_bytes"] < 3000000
    )
    data = api(f"artifacts/{artifact_id}/zip")
    assert (
        hashlib.sha256(data).hexdigest() == zip_hash
        and len(data) == artifact["size_in_bytes"]
    )
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert sorted(z.namelist()) == ["SHA256SUMS", package]
        assert (
            0 < z.getinfo(package).file_size < 2500000
            and z.getinfo("SHA256SUMS").file_size < 200
        )
        assert (
            z.testzip() is None
            and hashlib.sha256(z.read(package)).hexdigest() == package_hash
        )
        assert z.read("SHA256SUMS").decode() == package_hash + "  " + package + "\n"
        out = Path("candidate") / target
        out.mkdir(parents=True)
        for name in z.namelist():
            (out / name).write_bytes(z.read(name))
    print(target, package, package_hash)
