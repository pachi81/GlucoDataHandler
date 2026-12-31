# Code signing policy — proposed (pending SignPath approval)

GlucoBox for PhoneBox is created and maintained by [Mikael57fr](https://github.com/Mikael57fr), based on GlucoDataHandler by Michael Pach under the MIT license.

The current prerelease is unsigned. The project intends to apply for [SignPath.io](https://about.signpath.io/) open-source code signing with a certificate provided by [SignPath Foundation](https://signpath.org/). No approval or certificate is claimed at this stage.

## Proposed roles and controls

- Committer, reviewer and release approver: Mikael57fr, repository owner and maintainer. External contributions must be reviewed before merge.
- SignPath and GitHub accounts responsible for signing must use MFA before production signing is enabled.
- Release artifacts are built from versioned source with GitHub Actions. The precise commit, build results and hashes must be checked before approval.
- The maintainer must approve each signing request manually. The workflow must never store private keys in the repository.
- Only GlucoBox-owned binaries are submitted for signing. Existing signatures on upstream runtime dependencies are preserved. Product metadata must be checked for the final signed build.
- Signed release checksums must be regenerated after signing, and Authenticode verification must pass before publication.

See [Privacy / Confidentialité](PRIVACY.md) for the application data flow and retention choices.
