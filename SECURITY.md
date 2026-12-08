# Security

## Reporting a vulnerability

Please report it privately through GitHub's "Report a vulnerability" button on the repository's Security tab, not in a public issue. Expect an answer within a week.

## What this tool does and doesn't do

- Everything runs locally. It makes no network requests and sends nothing anywhere.
- `/cs settings` starts a local server on `127.0.0.1` only, on a random port, behind a secret URL token. It checks the `Host` and `Origin` headers (against DNS rebinding and cross-site requests), validates JSON, backs up the previous file and writes atomically. It stops when you press Done or after 30 idle minutes.
- `redact` replaces key-shaped credentials in transcripts, prompt history and the paste cache. It is a dry run unless you pass `--apply`. It keeps **no backup** on purpose, because a backup would keep the secret on disk. It skips files changed in the last two minutes, and it never rewrites a line in a way that would break the transcript's JSON.
- The auto-redact hook (`hooks install`) only touches the transcript of the session that just ended, and only if it lives inside a profile's `projects` folder.
- Secrets for API-key and Bedrock-token profiles are kept in macOS Keychain or the Linux system keyring. They are never written to the registry, the launcher or `~/.zshrc`. The tool never asks for a key in chat.
- Every edit to a `settings.json` is backed up to `~/.claude-sync-backups/` first (the newest five per file are kept).

Rotating a leaked credential is always the real fix; redaction only stops it spreading.
