---
name: cs
description: claude-sync. Share one folder's sessions and memory between the cc and cc-enterprise profiles so either can resume the other's chats. Only run when the user invokes /cs.
argument-hint: help | enable [--all] | disable | status | browser | resume <id> | scan | redact | tidy | mirror | spend | settings | onboard | profile | hooks | security
disable-model-invocation: true
---

Run the script with the user's subcommand (default `status`) and this session's **primary working directory** (from the environment info, not wherever the shell has `cd`'d since):

```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py <enable|disable|status|browser> "<primary working directory>"
```

Some subcommands don't take a folder:

- `/cs help`: show the user the cheat sheet. Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py help` and print its output as is, without summarising it.

- `/cs enable --all`: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py enable --all` links every split folder that has no memory conflict, and lists the ones that do. Offer to hand-merge those (see below), one folder at a time.
- `/cs resume <id-prefix> [profile]`: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py resume <prefix> [profile]` prints the exact command to paste. If they have a `csr` shell function, it runs the same command.
- `/cs scan [--all]`: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py scan [--all]` lists transcripts containing key-shaped credentials (`--all` adds password/token-assignment-only matches), with counts and line numbers only. Never open those lines or repeat their contents. Tell the user which sessions are affected and that rotating the credential is the fix.

- `/cs spend`: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py spend` prints estimated spend per week and per profile, plus the top folders this week. Say it's an estimate at Anthropic list prices; their Bedrock bill may differ.
- `/cs tidy`, `/cs mirror`, `/cs redact`: run without `--apply` first (a dry run) and show the plan.
  - `tidy` archives empty sessions to `~/.config/claude-sync/archive` (restorable).
  - `mirror` links one-sided skills into the other profile. It only lists plugin and MCP drift, with the command to fix each.
  - `redact` replaces key-shaped credentials in transcripts, prompt history and paste cache. It keeps **no backup** and can't be undone.

  Run `--apply` only after the user says yes to that specific plan. For `redact`, remind them that rotating the keys is the real fix.
- `/cs settings`: start `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py settings` **in the background** (it's a local server that runs until the user presses Done, or 30 idle minutes) and give the user the URL it prints. It edits both profiles' `settings.json`, validating JSON and backing up the previous file to `~/.config/claude-sync/backups/`.

- `/cs onboard`: set up a new profile (Claude.ai login, Anthropic API key, or another Bedrock account). The wizard is interactive, so tell the user to run it in their own terminal: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/cs/cs.py onboard`. If they'd rather do it here, ask the same questions with the question tool, then run `cs.py profile add <name> --auth subscription|api-key|bedrock [--region R] [--aws-profile P | --keychain SERVICE | --aws-keys]`. **Never ask for an API key, token or AWS access key in chat.** (`--aws-keys` keeps the access key ID and secret as two entries in the secret store; the user stores each one through the hidden prompt.) It goes into the system secret store (macOS Keychain, or `secret-tool` on Linux) through a hidden prompt that the user runs in a terminal; `cs.py onboard` and `cs.py profile add` print the exact command. Both check the machine first (`claude`, the secret tool, `aws`, a writable shell rc) and change nothing if a check fails.
- `/cs security [--apply]`: audit every profile for the common ways data gets exposed: Claude allowed to read `.env`, keys, `~/.aws` and `~/.ssh` (there is no `.claudeignore`; the real mechanism is `permissions.deny` in settings.json), the auto-redact hook being off, and **Bedrock model invocation logging being off** (then nothing records what was sent to the model). Run it without `--apply` first and show the result. `--apply` adds the deny rules and installs the hook after backing up settings; it never turns Bedrock logging on (that needs the user's AWS permissions and a private, encrypted destination, so point them to the console steps the command prints). Say plainly that deny rules stop Claude's Read tool, not a shell command.
- `/cs hooks [install|remove|status]`: the SessionEnd hook in every profile redacts key-shaped credentials from each session as it ends. New profiles inherit it from cc's settings.
- `/cs profile [list|check|remove <name>]`: list profiles, check that each one can launch (files, launcher, Keychain item, AWS login), or unregister one. Removing a profile leaves its files in place.

Show the user the script's output. Then:

- `enable` exits 2 with `CONFLICTS` when memory files differ between profiles. For each listed pair:
  1. Read both files.
  2. Draft one merged version. For a `MEMORY.md` index, take the union of lines and drop duplicates. For a fact file, keep every fact, and where the two disagree, say which side is newer (file mtime) and flag it.
  3. Show the user the merged text and what changed from each side, and **ask for approval**. Don't write until they approve.
  4. Write the approved text to **both** paths, then re-run `enable`.
- A `.jsonl` in `CONFLICTS` is a session that was continued separately in both profiles. Don't merge transcripts. Show each copy's line count, mtime and last user prompt, ask the user which one to keep, copy it over the other, then re-run `enable`.
- `enable` never deletes without first writing a backup to `~/.config/claude-sync/backups/`. Mention the backup path.
