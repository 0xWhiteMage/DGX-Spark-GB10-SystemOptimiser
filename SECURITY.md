# Security policy

## Supported versions

Security fixes are applied to the current release branch and `main` when applicable. Older development branches are not supported.

| Version | Supported |
| --- | --- |
| v0.3.3 release branch/tag | Yes |
| v0.3.2 release tag | Superseded by v0.3.3; scan evidence is green, but it predates the guided-interface polish pass |
| v0.3.1 release tag | Superseded by v0.3.3; scan evidence is green, but it lacks the final documentation/media walkthroughs and hostname-cluster entry fix |
| v0.3.0 release tag | Superseded by v0.3.3; its test fixtures predate the RepoBeagle v1.205.0 green-scan hygiene commit, and it lacks later UX/documentation fixes |
| `main` / v0.2 line | Yes, until superseded |
| Older development branches | No |

## Reporting a vulnerability

Please do **not** open a public issue for a vulnerability, exploit path, credential-handling problem, supply-chain concern, or unsafe system-modification behaviour.

Email **mage@kearugalabs.com** with:

- the affected commit/tag and command path;
- what the utility can write, execute, expose, or bypass;
- a minimal reproduction or proof-of-concept;
- whether the issue affects local use, SSH/multi-host use, rollback, self-update, or installation;
- any suggested coordinated-disclosure timing.

You should receive an acknowledgement within 72 hours. If the report is sensitive, say so in the subject line and omit secrets or personal data from the initial email.

## Security-sensitive behaviour to review before use

This project intentionally modifies operating-system configuration. Before applying it, review:

- persistent systemd/sysctl/udev/tmpfiles/module-configuration writes;
- UEFI display-memory requests and reboot-dependent rollback;
- service-disable and firmware-refresh scheduling behaviour;
- SSH host-key trust, multi-host target lists, sudo handling, and temporary remote payload execution;
- rollback state in `/var/lib/dgxgb10tweak/state.json`;
- consent-based GitHub update checks and the current lack of cryptographic release signing.

Use `sparktuner setup --dry-run --yes` and the agent-audit instructions in the README before approving real mutation.

## Supply-chain notes

- The optimiser is dependency-light Python plus shell installation glue.
- GitHub Actions pin third-party actions by commit.
- RepoBeagle scans the repository and publishes a report/badge.
- Release assets should be compared with the tagged source. SHA-256 checksums are published with GitHub releases where provided.
- Update payloads are syntax-checked but not yet cryptographically signed because no maintainer release-signing key currently exists.
