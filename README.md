# claude-sync

`/cs` lets any of your Claude Code profiles resume a chat that another profile started. It does this by sharing each folder's sessions and memory across profiles. Commands for linking folders, resuming sessions, adding profiles, handling secrets and housekeeping are all in the **[cheat sheet](skills/cs/HELP.md)**.

Install: symlink `skills/cs` into each profile's skills folder, e.g. `ln -s "$PWD/skills/cs" ~/.claude/skills/cs`.

Run the self-check with `python3 skills/cs/test_cs.py`.
