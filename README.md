# profile-sync

`/cs` lets any of your Claude Code profiles resume a chat that another profile started. It does this by sharing each folder's sessions and memory across profiles. Commands for linking folders, resuming sessions, adding profiles, handling secrets and housekeeping are all in the **[cheat sheet](skills/cs/HELP.md)**.

## Install

As a plugin:

```
/plugin marketplace add <github-user>/<repo>
/plugin install profile-sync@profile-sync-marketplace
```

## What it touches

Everything is local; nothing is sent anywhere. It reads and writes under `~/.claude*` (sessions, memory, `settings.json`), `~/.config/claude-sync/` (registry, backups, archive, cache; or `$XDG_CONFIG_HOME/claude-sync`) and a marked block in `~/.zshrc` (or `~/.bashrc`). Commands that change things (`tidy`, `mirror`, `redact`) do a dry run first and need `--apply`. `redact` keeps no backup. `settings` backs up each file before editing.

## Safety

See [SECURITY.md](SECURITY.md). In short: local only, dry run before any change, backups for settings edits, and `/cs` never runs unless you type it (`disable-model-invocation`). `redact` deliberately keeps no backup, since a backup would keep the secret.

Windows is not supported.

## Requirements

Python 3.8+ and a zsh or bash shell, on macOS or Linux. Secrets for API-key and Bedrock-token profiles are kept in macOS Keychain, or in the system keyring via `secret-tool` (libsecret-tools) on Linux.

## Tests

`python3 skills/cs/test_cs.py` (uses a throwaway home folder; runs on macOS and Linux).

## License

MIT
