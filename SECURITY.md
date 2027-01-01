# Security

## Reporting a problem

Email [support@greyskullanalytics.com](mailto:support@greyskullanalytics.com) with "Gander security" in the subject. Please do not open a public issue for a vulnerability. You will get a reply within a few working days.

## What Gander touches

- Profiling stores **sample values** from your data in the Gander database. Anyone who can read that database can read them.
- Tests are SQL that a flight runs with its account's token. Do not let untrusted users write to Gander's tables.
- Never put a MotherDuck token or a webhook URL in a file, a log or a commit. Use an environment variable or a CI secret.

The detail is in [Security and privacy](docs/13-security.md).

## Supported versions

Gander is in preview. Only the latest release gets fixes.
