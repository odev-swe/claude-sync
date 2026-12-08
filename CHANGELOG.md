# Changelog

## 0.1.0

- First public release as a plugin: `/cs` shares sessions and memory between Claude Code profiles.
- Runs on macOS and Linux (Keychain or libsecret for stored keys; zsh or bash launchers).
- Bedrock profiles can use an AWS access key ID + secret kept in Keychain / the system keyring (`profile add --aws-keys`, or `onboard` option 3).
- `/cs security [--apply]` audits profiles for readable secrets, a missing auto-redact hook and Bedrock invocation logging being off. `onboard` offers the same protections for a new profile.
- Everything the tool keeps for itself (profile list, backups, archive, cache, shell-rc backups) now lives in `~/.config/claude-sync/` (or `$XDG_CONFIG_HOME/claude-sync`). Files from older versions move there automatically, once, and nothing is overwritten.
- `profile add` and `onboard` check the machine first (`claude`, `secret-tool`/`security`, `aws`, a writable shell rc) and change nothing if a check fails. If a later step fails, everything is rolled back.
- `hooks status` flags an auto-redact hook that points at a path that has moved, and `hooks install` repairs it.
