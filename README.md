# Native Kerberos ARM validation

This independent build branch uses the [1.22.4 recipe](https://github.com/Hirundo-io/krb5-feedstock/tree/9dec16b58e678a0cca2ab001e1f0e3be95d21f27) derived from [conda-forge](https://github.com/conda-forge/krb5-feedstock/tree/e01ae6dfb4dd2409d2486b6d9121da34ff18c63b). See LICENSE.txt and licenses/MIT-Kerberos-NOTICE.

The workflow runs only on pushes to this branch. It verifies the MIT release signature and compares all signed sources against the upstream tag, including the known release stamp and generated files. The public signing key was independently obtained from the Ubuntu source distribution. The optional fallback extracts only the original signed MIT tarball from an independently pinned archive.

The build uses locked conda-forge inputs, the OpenSSL 3.5 variant and ordinary Conda package tests. Linux uses the 2.17 sysroot. On Apple Silicon the hosted Xcode 16.4 SDK 15.5 replaces SDK 14.5 for this build only. The deployment target remains macOS 11.0.

Each job checks native library identities, minimum platform versions, exported symbols and local OpenSSH and libcurl loading. Successful jobs retain the dynamic package and SHA-256 as short-lived workflow artifacts. They have no package publishing step.
