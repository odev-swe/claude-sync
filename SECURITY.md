# Security

## Reporting a vulnerability

Please report it privately through GitHub's "Report a vulnerability" button on the repository's Security tab, not in a public issue. Expect an answer within a week.

## What this tool does and doesn't do

- Everything runs locally. It makes no network requests and sends nothing anywhere.
- `/cs settings` starts a local server on `127.0.0.1` only, on a random port, behind a secret URL token. It checks the `Host` and `Origin` headers (against DNS rebinding and cross-site requests), validates JSON, backs up the previous file and writes atomically. It stops when you press Done or after 30 idle minutes.
- `redact` replaces key-shaped credentials in transcripts, prompt history and the paste cache. It is a dry run unless you pass `--apply`. It keeps **no backup** on purpose, because a backup would keep the secret on disk. It skips files changed in the last two minutes, and it never rewrites a line in a way that would break the transcript's JSON.
- The auto-redact hook (`hooks install`) only touches the transcript of the session that just ended, and only if it lives inside a profile's `projects` folder.
- Secrets for API-key, Bedrock-token and AWS access-key profiles (the key ID and secret are two separate entries; the launcher reads them at start and exports them for that one command only) are kept in macOS Keychain or the Linux system keyring. They are never written to the registry, the launcher or `~/.zshrc`. The tool never asks for a key in chat.
- Every edit to a `settings.json` is backed up to `~/.config/claude-sync/backups/` first (the newest five per file are kept).

## Staying safe with Claude Code

`/cs security` audits your profiles, and `onboard` offers the same fixes for a new profile:

- **Secret files:** Claude can read anything you can. Claude Code has no `.claudeignore`; the real control is `permissions.deny` in `settings.json`. The tool adds rules for `.env`, `*.pem`, `*.key`, `secrets/`, `~/.aws` and `~/.ssh`. These stop Claude's Read tool, not a shell command, so treat them as a guardrail, not a sandbox.
- **Bedrock invocation logging:** if it is off, nothing records which prompts and files were sent to the model, and CloudTrail doesn't keep their content. The tool checks it with `aws bedrock get-model-invocation-logging-configuration` and warns when it is off. It never turns it on for you: it needs your AWS permissions, and the logs hold full prompts and replies, so the destination must be a private, encrypted S3 bucket or CloudWatch log group.
- **Transcripts:** keys you paste into a chat stay on disk. Turn on the auto-redact hook, run `/cs scan` for old ones, and rotate anything that leaked.

Rotating a leaked credential is always the real fix; redaction only stops it spreading.
