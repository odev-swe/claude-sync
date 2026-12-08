# claude-sync cheat sheet

Share one folder's chats and memory across your Claude Code profiles (for example `cc` and `cc-work`),
so any profile can resume any session.

Run a command in two ways:

- **Inside Claude:** `/cs <command>`, for example `/cs status`.
- **In a terminal:** `python3 <plugin dir>/skills/cs/cs.py <command>`.

Show this sheet with `/cs help` or `cs.py help`.

---

## Every day

| I want to… | Do this |
|---|---|
| Resume a chat from any terminal | `/cs resume 98ae` prints the exact command (the first 4+ characters of the session ID). Paste it. Optional shortcut, if you add `csr() { eval "$(python3 /path/to/cs.py resume "$@")"; }` to your shell rc, then `csr 98ae` runs it for you. |
| Resume a chat in a specific profile | `csr 98ae enterprise` (or any profile name) |
| Find a chat by what I typed | `/cs browser`, then type in the search box (`/` focuses it, Esc clears it) |
| See where I am | The status line: `👤 cc · 🔗 linked` or `🏢 enterprise · ✂ split (4 sessions in cc)` |

`✂ split` means this folder has chats in more than one profile. Run `/cs enable` inside the folder to share them.

## Linking folders

| Command | What it does |
|---|---|
| `/cs status` | Lists linked, split and broken folders. Warns if the profiles' cleanup periods differ. |
| `/cs enable` | Links the current folder across every profile. It backs up first, then stops if memory files differ (Claude helps you merge them). |
| `/cs enable --all` | Links every split folder that has no conflicts, and lists the ones that need a merge. |
| `/cs disable` | Unlinks the current folder. Each profile gets its own full copy again. |
| `/cs resume <id> [profile]` | Prints the exact resume command instead of running it (the optional `csr` shortcut runs it). |

Linking only covers the folder you're in, not its subfolders. Backups go to `~/.config/claude-sync/backups/` (the newest 5 per folder).

## Profiles (accounts)

| Command | What it does |
|---|---|
| `cs.py onboard` | **Add a profile, step by step.** It covers a Claude.ai login, an Anthropic API key, or another Bedrock account. Run it in a terminal. |
| `/cs profile list` | Lists every profile, its folder, how it signs in, and how many folders it shares |
| `/cs profile check [name]` | Checks a profile is ready: folder, launcher, Keychain item, AWS login |
| `/cs profile remove <name>` | Unregisters a profile and deletes its launcher. Its files stay where they are. |

A new profile:
- becomes a command of the same name (e.g. `cc-max`)
- copies cc's settings
- shares every linked folder and your skills
- stores its key in macOS Keychain, never in a file

For a Claude.ai login, run the new command once and type `/login`.

## Secrets

| Command | What it does |
|---|---|
| `/cs scan` | Lists chats containing key-shaped credentials. It shows only counts and line numbers. `--all` adds the noisy password/token matches. |
| `/cs redact` | Dry run of removing those credentials from chats, prompt history and paste cache |
| `/cs redact --apply` | Does it. **No backup, can't be undone.** Rotating the key is still the real fix. |
| `/cs security` | Audits every profile: can Claude read `.env`, keys, `~/.aws`, `~/.ssh`? Is auto-redact on? Is Bedrock invocation logging on? Changes nothing. |
| `/cs security --apply` | Adds the secret-read deny rules and turns on auto-redact (settings backed up first). It never turns Bedrock logging on for you; it tells you how. |
| `/cs onboard` → Bedrock → option 3 | Bedrock with an AWS access key ID + secret kept in Keychain / the system keyring (two entries). Prefer an AWS profile or SSO if you can; long-lived keys are riskier if they leak. |
| `/cs hooks status` | Shows whether auto-redact is on. It cleans each chat when the session ends. |
| `/cs hooks install` / `remove` | Turns auto-redact on or off in every profile |

## Housekeeping

| Command | What it does |
|---|---|
| `/cs browser` | Opens the overview page: sessions, key rack, memory, spend, profile differences |
| `/cs settings` | Edits any two profiles' `settings.json` side by side in your browser (runs until you press Done) |
| `/cs spend` | Estimated spend per week, per profile and per top folder. It uses Anthropic list prices; your Bedrock bill may differ. |
| `/cs tidy` → `--apply` | Archives empty chats (only `/clear`, `/cd`, …) to `~/.config/claude-sync/archive/` |
| `/cs mirror` → `--apply` | Shares skills between profiles. It also lists plugin and MCP differences with the command to fix each. |

Commands that end in `--apply` show a dry run first. Nothing changes until you add `--apply`.

---

## Where things live

| Path | What |
|---|---|
| `~/.claude/projects/<folder>/` | The real, shared sessions and memory (cc owns them) |
| `~/.claude-<name>/projects/<folder>` | A symlink to the folder above, for every other profile |
| `~/.config/claude-sync/profiles.json` | The list of profiles |
| `~/.zshrc` (between `# >>> claude-sync profiles >>>` markers) | Generated launchers. Don't edit by hand; use `cs.py profile …`. |
| `~/.config/claude-sync/backups/` | Backups of linked folders and settings |
| `~/.config/claude-sync/archive/` | Chats archived by tidy. Move one back into its project folder to restore it. |
| The plugin folder | The source. Installed by `/plugin install`, or symlinked into `~/.claude/skills/cs`. |

## When something looks wrong

| Problem | What to do |
|---|---|
| `⚠ link broken` | A profile's folder symlink points somewhere else. Check `/cs status`, then fix or delete that symlink. |
| `CONFLICTS` from enable | Memory files or chats differ between profiles. Ask Claude to merge them (`/cs enable` walks through it), then run it again. |
| `csr` not found | It's an optional shell function you add yourself (see above) |
| New profile can't sign in | `/cs profile check <name>` says which part is missing |
| `damaged claude-sync block` | The markers in `~/.zshrc` were edited. Fix or delete the lines between them, then retry. |
| Undo a link | `/cs disable`, or restore from `~/.config/claude-sync/backups/<folder>-<date>.tgz` |
| Check the tool itself | `python3 skills/cs/test_cs.py` (uses a throwaway home folder) |
