"""Stage exact public Conda archives for a bounded native build without publishing."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
target = sys.argv[1]
if target not in ["linux-aarch64", "osx-arm64"]:
    raise ValueError("Unsupported platform")
specs = Path(target) / "specs"
records = json.loads((specs / (target + ".json")).read_text())
spec = (specs / ("default_" + target + "_conda_spec.txt")).read_text().splitlines()
source = "https://conda.anaconda.org/conda-forge/"
urls = {r.split("#")[0]: r.split("#")[1] for r in spec if r.startswith(source)}
assert len(urls) == len(records)
for subdir in ["noarch", target]:
    index = {
        "info": {"subdir": subdir},
        "packages": {},
        "packages.conda": {},
        "repodata_version": 1,
    }
    folder = Path("snapshot") / subdir
    if "--plan" not in sys.argv:
        folder.mkdir(exist_ok=True, parents=True)
    for name, item in sorted(records.items()):
        if item["subdir"] != subdir:
            continue
        assert name == Path(name).name and name.endswith((".conda", ".tar.bz2"))
        url = source + subdir + "/" + name
        assert urls[url] == item["sha256"]
        assert (
            0
            < max(item["timestamp"], item.get("indexed_timestamp") or 0)
            < 1796903160000
        )
        key = "packages.conda" if name.endswith(".conda") else "packages"
        index[key][name] = item
        if "--plan" in sys.argv:
            continue
        dest = folder / name
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                archive = Path(temp) / name
                subprocess.run(
                    [
                        "curl",
                        "-fsS",
                        "--max-time",
                        "120",
                        "--retry",
                        "2",
                        "-o",
                        str(archive),
                        url,
                    ],
                    check=True,
                )
                assert hashlib.sha256(archive.read_bytes()).hexdigest() == urls[url]
                archive.rename(dest)
        assert dest.stat().st_size == item["size"]
        assert hashlib.sha256(dest.read_bytes()).hexdigest() == urls[url]
    if "--plan" not in sys.argv:
        (folder / "repodata.json").write_text(json.dumps(index))
    print(subdir, len(index["packages"]) + len(index["packages.conda"]))
