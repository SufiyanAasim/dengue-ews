# Security policy

## Supported versions

| Version | Supported |
| :--- | :---: |
| 1.0.x | Yes |
| < 1.0 | No |

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

- Preferred: use GitHub's **Report a vulnerability** button on the repository's Security tab
  (private vulnerability reporting).
- Or email the maintainer at sufiyanaasim@outlook.com with "SECURITY" in the subject.

Include the affected endpoint or file, steps to reproduce, and the impact you expect. You will
get an acknowledgement within 5 working days and a plan or fix within 30 days. We will credit
you in the release notes unless you prefer otherwise.

## Scope and design notes

- The API is read-mostly and has no user accounts or personal data; all data is public and
  aggregated.
- Inputs are validated with Pydantic; errors use RFC 7807 responses without stack traces.
- Every client is rate limited and every request has a time limit (`RATE_LIMIT_PER_MINUTE`,
  `REQUEST_TIMEOUT_SECONDS`).
- CORS allows only the configured frontend origins, without credentials.
- Secrets (database URLs) come from environment variables and are never committed;
  `.env` is ignored by git.
- Dependencies are pinned and checked weekly by Dependabot and the Security workflow.
