# Glossary

**Profile**: A separate Claude Code identity, meaning its own config home plus the account and region it bills to (e.g. `cc`, `cc-enterprise`, `cc-max`). Any number can exist; each is registered with claude-sync and launched by a command of the same name. Profiles keep their own settings and permissions.

**Session**: One saved conversation. You resume a session, from any profile, with its full history.

**Project bucket**: The per-folder store that holds a folder's sessions and per-project memory. Each profile has its own bucket per folder unless the folder is linked.

**Linked folder**: A folder whose project bucket is shared by all profiles. You opt in one folder at a time; linking a folder does not link its subfolders. Folders that aren't linked stay split per profile.

**Owner profile**: The profile that holds a linked folder's real bucket (`cc`, i.e. `~/.claude`). Every other profile points to it.

**Split folder**: A folder that has sessions in more than one profile but isn't linked. It can be linked.

**Memory**: Facts a profile remembers about a project between sessions. Memory lives in the project bucket, so in a linked folder every profile sees the same memory.

**Resume**: Continuing an existing session with its full history, as opposed to a handoff summary. In a linked folder, any profile can resume any session.
