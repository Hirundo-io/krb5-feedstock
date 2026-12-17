# MIT Kerberos 1.22.4 for Linux ARM64 and Apple Silicon

These downstream Conda archives were [built natively](https://github.com/Hirundo-io/krb5-feedstock/actions/runs/50051977305) and [independently verified](https://github.com/Hirundo-io/krb5-feedstock/actions/runs/50053483768). MIT signed the source. The downstream binaries are pinned by SHA-256 and have no independent signature. Both contain the MIT notices.

Each platform directory includes the build inputs, recipe and source hashes in provenance.json. The Linux build targets glibc 2.17. It produced configure warnings for thread-safe lookups. The relevant imported symbols matched the previous package. Thread safety has not been independently established. The Apple Silicon build uses the Xcode 16.4 SDK 15.5 with a macOS 11 minimum.

Install using the exact commit and package digest. Resolve dependencies from conda-forge.
