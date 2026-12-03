# Deployment and Operations Guidelines

Follow the repository-level [engineering guide](../CLAUDE.md).

## Change control

- Keep local development, test and production environments separate.
- Never deploy automatically following a code or documentation edit. Obtain explicit authorization for the target environment and release.
- Do not alter infrastructure, service configuration, network access, credentials or production data without approved scope.
- Keep operational secrets and personal calendar data outside Git and public documentation.

## Release readiness

For an authorized release, review the intended diff, relevant test/build results, configuration compatibility, data preservation, rollback approach and health verification. Report the actual outcome and remaining risks. Do not claim that a local build proves deployment success.
