# MIT Kerberos 1.22.4 for Linux x86-64

This downstream Conda runtime was built natively from the [MIT release](https://web.mit.edu/kerberos/krb5-1.22/) with [recipe 9dec16b](https://github.com/Hirundo-io/krb5-feedstock/tree/9dec16b58e678a0cca2ab001e1f0e3be95d21f27). The [upstream feedstock update](https://github.com/conda-forge/krb5-feedstock/pull/62) is pending. This archive is maintained separately from conda-forge.

The original compressed source passed [MIT signature verification](https://kerberos.org/dist/index.html) with fingerprint `C4493CB739F4A89F9852CBC20CBA08575F8372DF`. The [build record](provenance.json) lists source and package hashes, build tools, exact inputs and variant. MIT signed the source. The downstream binary has a SHA-256 checksum and no independent signature.

The build used conda-build 26.7.1 offline with the linux-64 OpenSSL 3.5 variant. All conda-forge inputs were at least seven days old. The package contains the MIT Kerberos notices under `info/licenses`. The recipe retains the conda-forge X.509 backport.

Four shared library names and 1,044 exported symbols matched the previous 1.22.3 build. OpenSSH 10.6p2 and libcurl 8.24.0 loaded these libraries with OpenSSL 3.5.10 in offline checks. Configure warned about thread-safe lookup functions. The lookup imports matched the previous package, but thread safety has not been independently established.

Use the full commit ID and SHA-256 for reproducible installs. The channel contains only the Linux x86-64 runtime. Resolve its dependencies from conda-forge.
