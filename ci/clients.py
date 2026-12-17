"""Check dynamic loading in a fresh process outside the build toolchain."""

import ctypes
import os
import subprocess
import sys
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without Python optimization")
prefix = Path("runtime").resolve()
linux = sys.platform == "linux"
libcurl = ctypes.CDLL(
    str(prefix / "lib" / ("libcurl.so" if linux else "libcurl.dylib"))
)
libcurl.curl_version.restype = ctypes.c_char_p
version = libcurl.curl_version().decode()
print(version)
assert "libcurl/8.24.0" in version and "OpenSSL/3.5.10" in version
assert libcurl.curl_global_init(3) == 0
libcurl.curl_global_cleanup()
if linux:
    images = {
        Path(line.split()[-1]).resolve()
        for line in Path("/proc/self/maps").read_text().splitlines()
        if "/lib" in line
    }
else:
    dyld = ctypes.CDLL(None)
    dyld._dyld_get_image_name.restype = ctypes.c_char_p
    images = {
        Path(os.fsdecode(dyld._dyld_get_image_name(i))).resolve()
        for i in range(dyld._dyld_image_count())
    }
for name in (
    "libkrb5",
    "libkrb5support",
    "libgssapi_krb5",
    "libk5crypto",
    "libssl",
    "libcrypto",
    "libcurl",
):
    path = (prefix / "lib" / (name + (".so" if linux else ".dylib"))).resolve()
    assert path in images, path
    print("Loaded", path.name)
ssh = subprocess.check_output(
    [prefix / "bin/ssh", "-V"], text=True, stderr=subprocess.STDOUT
)
print(ssh)
assert "OpenSSH_10.6p2" in ssh and "OpenSSL 3.5.10" in ssh
