#!/usr/bin/env python3
"""claude-sync: share a folder's sessions + memory between Claude Code profiles.

usage: cs.py enable [folder | --all] | disable [folder] | status | browser | badge [folder]
       cs.py resume <session-id-prefix> [cc|enterprise] | scan [--all] | spend | settings
       cs.py tidy | mirror | redact   (dry run; add --apply to do it)
       cs.py onboard   (guided set-up for a new profile; run it in a terminal)
       cs.py hooks install|remove|status   (auto-redact each session when it ends)
       cs.py security [--apply]   (audit: secret-read rules, redact hook, Bedrock invocation logging)
       cs.py profile list | check [name] | add <name> --auth subscription|api-key|bedrock [...] | remove <name>

The owner profile (~/.claude) keeps the real project bucket; every other profile
(listed in ~/.config/claude-sync/profiles.json) gets a symlink to it.
"""
import filecmp, html, json, os, re, shlex, shutil, subprocess, sys, tarfile, time
from datetime import datetime
from functools import lru_cache
from pathlib import Path

HOME = Path.home()
OWNER = HOME / ".claude"
# Everything claude-sync keeps for itself lives in one folder: ~/.config/claude-sync (or $XDG_CONFIG_HOME/claude-sync).
# Profile config folders (~/.claude, ~/.claude-work, ...) stay where Claude Code expects them.
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "claude-sync"
BACKUPS = CONFIG / "backups"
KEEP_BACKUPS = 5  # per folder
REGISTRY = CONFIG / "profiles.json"
DEFAULT_PROFILES = [
    {"name": "cc", "dir": "~/.claude", "auth": "subscription", "launcher": "manual"},
]
MAC = sys.platform == "darwin"
# Launchers go in ~/.zshrc, or ~/.bashrc for bash users on Linux (zsh functions and bash functions are the same here).
ZSHRC = HOME / (".bashrc" if not MAC and os.environ.get("SHELL", "").endswith("bash") and not (HOME / ".zshrc").exists() else ".zshrc")


def secret_get(svc):
    """Shell snippet that prints a stored secret: macOS Keychain, else libsecret (secret-tool)."""
    return f"security find-generic-password -s {svc} -w" if MAC else f"secret-tool lookup service {svc}"


def secret_add_hint(svc):
    """Command the user runs in their own terminal to store a secret (hidden prompt)."""
    return (f'security add-generic-password -s {svc} -a "$USER" -w' if MAC
            else f"secret-tool store --label={svc} service {svc}")


def aws_key_svcs(base):
    """The two keyring entries behind an access-key profile."""
    return f"{base}-key-id", f"{base}-secret"


def read_secret(svc):
    """The stored secret, or None. Never printed."""
    cmd = secret_get(svc).split()
    if not shutil.which(cmd[0]):
        return None
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def store_secret(svc):
    """Hidden-prompt store into Keychain / the system keyring. True when it worked."""
    cmd = (["security", "add-generic-password", "-U", "-s", svc, "-a", os.environ.get("USER", "claude"), "-w"] if MAC
           else ["secret-tool", "store", f"--label={svc}", "service", svc])
    return subprocess.run(cmd).returncode == 0


def missing_hint(svc):
    """secret_add_hint, escaped for use inside a double-quoted echo in a launcher."""
    return secret_add_hint(svc).replace('"', '\\"')


def open_url(target):
    import webbrowser
    webbrowser.open(target if "://" in str(target) else Path(target).resolve().as_uri())
BLOCK_START, BLOCK_END = "# >>> claude-sync profiles >>>", "# <<< claude-sync profiles <<<"


def key(folder):
    return re.sub(r"[^a-zA-Z0-9]", "-", str(folder))


def pair(k):
    """(owner bucket, {other profile: bucket})"""
    b = buckets(k)
    own = b.pop(owner_name())
    return own, b


def state(k):
    """linked: every other profile that has the folder reaches the owner's bucket. split: separate copies
    exist in more than one profile (or alongside a link). single: only one copy, nothing to merge."""
    o, _ = pair(k)
    if o.is_symlink():
        return "broken"  # the owner must hold real files
    ls = link_states(k)
    if "broken" in ls.values():
        return "broken"
    own = sum(v == "own" for v in ls.values())
    if not own and "linked" in ls.values():
        return "linked"
    return "split" if own + (1 if o.is_dir() else 0) > 1 or (own and "linked" in ls.values()) else "single"


def sessions(b):
    if not b.is_dir():
        return []
    return sorted(b.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)


TS = re.compile(rb'"timestamp":\s*"([^"]+)"')


@lru_cache(maxsize=None)
def _active(path, mtime, size):
    with open(path, "rb") as f:
        for n in (1 << 16, 1 << 20, 1 << 23):  # a single tool-output line can be megabytes
            f.seek(max(0, size - n))
            found = TS.findall(f.read())
            if found:
                try:
                    return datetime.fromisoformat(found[-1].decode().replace("Z", "+00:00")).timestamp()
                except ValueError:
                    break
            if n >= size:
                break
    return mtime


def active(s):
    """When the session last had a message. File mtime lies: old transcripts get touched."""
    st = s.stat()
    return _active(str(s), st.st_mtime, st.st_size)


def files(root):
    if not root.is_dir() or root.is_symlink():
        return []
    return [p.relative_to(root) for p in root.rglob("*") if p.is_file()]


def is_prefix(a, b):
    if a.stat().st_size > b.stat().st_size:
        return False
    with a.open("rb") as fa, b.open("rb") as fb:
        while chunk := fa.read(1 << 20):
            if chunk != fb.read(len(chunk)):
                return False
    return True


def conflict(a, b):
    """Same path on both sides, different content. A session copied across and then
    continued on one side is a prefix of the other: not a conflict, keep the longer."""
    if filecmp.cmp(a, b, shallow=False):
        return False
    return not (a.suffix == ".jsonl" and (is_prefix(a, b) or is_prefix(b, a)))


def merge(src, dst):
    # rename (not copy) so a session still open on the other side keeps its inode
    for entry in src.iterdir():
        t = dst / entry.name
        if not t.exists() and not t.is_symlink():
            entry.rename(t)
        elif entry.is_dir() and t.is_dir() and not t.is_symlink():
            merge(entry, t)
        elif entry.is_file() and t.is_file():
            if entry.stat().st_size > t.stat().st_size:
                entry.replace(t)  # grown session: the longer copy wins (conflicts were checked)
        else:
            # a file in one profile where the other has a folder: enable_key refuses this case first
            raise RuntimeError(f"type mismatch, not merged: {entry} vs {t}")
        # else: identical, or dst already has the longer copy


def enable(folder):
    return enable_key(key(folder), folder)


def enable_all():
    linked, blocked = [], []
    for r in rows():
        if r["state"] == "split":
            (linked if enable_key(r["key"], short(r["folder"])) == 0 else blocked).append(short(r["folder"]))
    print(f"\n{len(linked)} linked" + (f"; {len(blocked)} need a memory merge first: {', '.join(blocked)}" if blocked else ""))
    return 2 if blocked else 0


def prune_backups(k):
    mine = re.compile(re.escape(k) + r"-\d{8}-\d{6}\.tgz")  # exact key: ".../workspace" must not prune ".../workspace-tofu"
    for old in sorted(p for p in BACKUPS.iterdir() if mine.fullmatch(p.name))[:-KEEP_BACKUPS]:
        old.unlink()


def enable_key(k, folder):
    o, others = pair(k)
    st = state(k)
    ls = link_states(k)
    if st == "broken":
        bad = [str(b) for n, b in others.items() if ls[n] == "broken"] or [str(o)]
        print(f"{', '.join(bad)}: symlink that doesn't point to the owner's real bucket {o}; fix it by hand", file=sys.stderr)
        return 1
    if st == "linked":
        pending = [n for n, v in ls.items() if v == "none"]
        for n in pending:
            others[n].parent.mkdir(parents=True, exist_ok=True)
            others[n].symlink_to(o)
        print(f"already linked: {folder}" + (f" (now also in {', '.join(label(n) for n in pending)})" if pending else ""))
        return 0
    o_res = o.resolve() if o.exists() else o
    real, seen_res = [], {o_res}
    for n, b in others.items():
        if ls[n] == "own":
            r = b.resolve()
            if r in seen_res:  # two profiles reaching one directory: never merge a folder into itself
                print(f"{b} is the same directory as another profile's bucket; fix profiles.json or the symlink by hand", file=sys.stderr)
                return 1
            seen_res.add(r)
            real.append(b)
    # conflict check: every copy against the current winner, plus file-vs-folder clashes
    win, kind, conflicts = {}, {}, []
    for b in [o] + real:
        fs = files(b)
        for r in fs:
            for parent in r.parents:
                if parent != Path(".") and kind.get(parent) == "file":
                    conflicts.append((win[parent], b / r))
                kind.setdefault(parent, "dir")
            if kind.get(r) == "dir":
                conflicts.append((b / r, f"a folder named {r} in another profile"))
                continue
            kind[r] = "file"
            if r in win:
                if conflict(win[r], b / r):
                    conflicts.append((win[r], b / r))
                elif (b / r).stat().st_size > win[r].stat().st_size:
                    win[r] = b / r  # longer continuation becomes the copy the next one is checked against
            else:
                win[r] = b / r
    if conflicts:
        print(f"CONFLICTS in {short(folder)}: make each pair identical, then re-run enable")
        for a, b in conflicts:
            print(f"  {a}\n  {b}\n")
        return 2
    BACKUPS.mkdir(parents=True, exist_ok=True)
    backup = BACKUPS / f"{k}-{time.strftime('%Y%m%d-%H%M%S')}.tgz"
    arc = lambda b: str(b.relative_to(HOME)) if b.is_relative_to(HOME) else str(b).lstrip("/")
    with tarfile.open(backup, "w:gz") as tar:
        for b in [o] + real:
            if b.is_dir():
                tar.add(b, arcname=arc(b))
    prune_backups(k)
    o.mkdir(parents=True, exist_ok=True)
    for b in real:
        merge(b, o)
        shutil.rmtree(b)
    for b in others.values():
        if not b.exists() and not b.is_symlink():
            b.parent.mkdir(parents=True, exist_ok=True)
            b.symlink_to(o)
    print(f"linked: {folder} into {', '.join(label(n) for n in others)}\n  backup: {backup}")
    return 0


def disable(folder):
    o, others = pair(key(folder))
    linked = [b for b in others.values() if b.is_symlink()]
    if not linked:
        print(f"not linked: {folder}")
        return 0
    for b in linked:
        b.unlink()
        if o.is_dir():
            shutil.copytree(o, b, symlinks=True)
    print(f"split: {folder} (each profile now has its own copy)")
    return 0


def all_keys():
    return sorted({p.name for _, d in profiles() if (d / "projects").is_dir() for p in (d / "projects").iterdir()})


def folder_of(k):
    """Real folder path, read from the cwd recorded in a session (bucket names are lossy)."""
    for b in buckets(k).values():
        for s in sessions(b)[:3]:
            with s.open(errors="ignore") as f:
                for i, line in enumerate(f):
                    if i > 50:
                        break
                    if '"cwd"' in line:
                        try:
                            return json.loads(line)["cwd"]
                        except (ValueError, KeyError):
                            pass
    return decode_key(k) or k


def decode_key(k):
    """Walk the filesystem matching bucket-name segments to real directory names."""
    def walk(d, rest):
        if not rest:
            return d
        try:
            names = [n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n))]
        except OSError:
            return None
        for n in sorted(names, key=len, reverse=True):
            nk = key(n)
            if rest == nk or rest.startswith(nk + "-"):
                found = walk(os.path.join(d, n), rest[len(nk) + 1:])
                if found:
                    return found
        return None
    return walk("/", k[1:]) if k.startswith("-") else None


def short(path):
    path, h = str(path), str(HOME)
    return "~" + path[len(h):] if path == h or path.startswith(h + "/") else path


def rows():
    """One row per folder that has sessions in at least one profile. by: {profile: [sessions]}
    for every profile holding a real copy (a linked folder has only the owner's)."""
    out = []
    for k in all_keys():
        o, others = pair(k)
        st = state(k)
        by = {owner_name(): sessions(o)}
        for n, b in others.items():
            if not b.is_symlink():
                by[n] = sessions(b)
        every = [s for ss in by.values() for s in ss]
        if not every:
            continue
        out.append(dict(key=k, folder=folder_of(k), state=st, by=by, newest=max(active(p) for p in every)))
    return sorted(out, key=lambda r: r["newest"], reverse=True)


def cleanup_days(profile):
    v = load(profile / "settings.json").get("cleanupPeriodDays")
    return 30 if v is None else v  # Claude Code's default


def status():
    days = {n: cleanup_days(d) for n, d in profiles()}
    if len(set(days.values())) > 1:
        print(f"⚠  cleanupPeriodDays differs ({', '.join(f'{label(n)} {v}' for n, v in days.items())}): "
              f"linked folders lose sessions older than {min(days.values())} days in all of them\n")
    for r in rows():
        if r["state"] == "linked":
            print(f"🔗 linked  {short(r['folder'])}  ({len(r['by'][owner_name()])} sessions)")
        elif r["state"] == "broken":
            print(f"⚠  broken  {short(r['folder'])}")
        elif r["state"] == "split":
            counts = ", ".join(f"{label(n)} {len(ss)}" for n, ss in r["by"].items() if ss)
            print(f"✂  split   {short(r['folder'])}  ({counts})")
    return 0


def current_profile():
    cfg = Path(os.environ.get("CLAUDE_CONFIG_DIR", OWNER)).expanduser().resolve()
    return next((n for n, d in profiles() if d.resolve() == cfg), owner_name())


def resume(prefix, want=None):
    """Print the resume command for a session id prefix. stdout is only the command, so
    `eval "$(cs.py resume 98ae)"` works; everything else goes to stderr."""
    if not re.fullmatch(r"[0-9a-fA-F-]{4,36}", prefix or ""):
        print("give at least 4 characters of a session id", file=sys.stderr)
        return 1
    if want and want not in names():
        want = next((n for n in names() if label(n) == want), None) or want
        if want not in names():
            print(f"unknown profile {want}; have {', '.join(names())}", file=sys.stderr)
            return 1
    hits = {}
    for k in all_keys():
        st = state(k)
        for n, b in buckets(k).items():
            if b.is_symlink():
                continue
            for s in b.glob(f"{prefix.lower()}*.jsonl"):
                hits.setdefault(s.stem, []).append((set(can_resume(k)) if n == owner_name() else {n}, s, k))
    if not hits:
        print(f"no session starts with {prefix}", file=sys.stderr)
        return 1
    if len(hits) > 1:
        print(f"{len(hits)} sessions start with {prefix}; add more characters:", file=sys.stderr)
        for sid, found in sorted(hits.items()):
            print(f"  {sid}  {short(folder_of(found[0][2]))}  {scrub(first_prompt(found[0][1]) or '')[:60]}", file=sys.stderr)
        return 1
    sid, found = next(iter(hits.items()))
    can = set().union(*(f[0] for f in found))
    order = [want, current_profile()] + names()
    prof = next(n for n in order if n in can)
    if want and want not in can:
        print(f"note: {sid[:8]} only lives in {', '.join(label(n) for n in sorted(can))}; /cs enable its folder to resume it anywhere", file=sys.stderr)
    print(f"cd {shlex.quote(folder_of(found[0][2]))} && {prof} --resume {sid}")
    return 0


def badge(folder):
    me = current_profile()
    k = key(folder)
    st = state(k)
    out = f"{'👤' if me == owner_name() else '🏢'} {label(me)}"
    if st == "linked":
        out += " · 🔗 linked"
    elif st == "broken":
        out += " · ⚠ link broken"
    else:
        elsewhere = {n: len(sessions(b)) for n, b in buckets(k).items() if n != me and not b.is_symlink()}
        elsewhere = {n: c for n, c in elsewhere.items() if c}
        if elsewhere:
            where = label(next(iter(elsewhere))) if len(elsewhere) == 1 else f"{len(elsewhere)} other profiles"
            out += f" · ✂ split ({sum(elsewhere.values())} sessions in {where})"
    print(out)
    return 0


# ---------------------------------------------------------------- browser page

SECRET = re.compile(r"token|key|secret|password|auth", re.I)


# Credential-shaped strings: removed from the whole page, and what `scan` looks for.
# ponytail: pattern list, not a full secret scanner; add shapes as they show up.
CREDENTIAL_KINDS = [
    ("AWS access key id", r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    # a bare 40-char run is too often a path or hash; require a secret-access-key label in front
    ("AWS secret key", r"(?i:(?:aws_?secret_?access_?key|secret_?access_?key|aws_?secret_?key)[\\\"'\s]*[:=]\s*[\\\"']*)(?-i:(?<![A-Za-z0-9/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+=]))"),
    ("Bedrock API key", r"\bABSK[A-Za-z0-9+/=]{20,}"),
    ("Anthropic key", r"\bsk-ant-[A-Za-z0-9_-]{10,}"),
    ("GitLab token", r"\bglpat-[A-Za-z0-9_-]{10,}"),
    ("GitHub token", r"\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"),
    ("Slack token", r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    ("JWT", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("password/token assignment", r"(?i:(?:secret|password|passwd|token|api[_-]?key)[\"']?\s*[:=]\s*[\"']?)[^\s\"'<&,;]{6,}"),
]
CREDENTIAL = re.compile("|".join(f"(?:{p})" for _, p in CREDENTIAL_KINDS))
KIND_RE = [(n, re.compile(p)) for n, p in CREDENTIAL_KINDS]


def scrub(text):
    return CREDENTIAL.sub("[hidden]", text)


NOISY = {"password/token assignment"}  # mostly config examples and docs; real keys have shapes


def scan(everything=False):
    """List sessions whose transcript contains credential-shaped text. Prints kinds, counts and
    line numbers only: the values never leave the files."""
    found, n_files = [], 0
    for n, k, s in all_transcripts():
        n_files += 1
        kinds = {}
        with s.open(errors="ignore") as f:
            for i, line in enumerate(f, 1):
                line = line.replace('\\"', '"').replace("\\n", "\n")  # JSON-escaped quotes hide `password":"x`
                if not CREDENTIAL.search(line):
                    continue
                for name, rx in KIND_RE:
                    if rx.search(line):
                        kinds.setdefault(name, []).append(i)
        if kinds:
            found.append(("linked" if state(k) == "linked" else label(n), k, s, kinds))
    rank = {n: i for i, (n, _) in enumerate(CREDENTIAL_KINDS)}
    strong = [f for f in found if set(f[3]) - NOISY]
    weak = [f for f in found if not set(f[3]) - NOISY]
    strong.sort(key=lambda f: min(rank[n] for n in f[3]))
    for prof, k, s, kinds in strong + (weak if everything else []):
        sub = f" (subagent {s.stem[:14]})" if s.parent.name == "subagents" else ""
        print(f"{prof:<10} {short(folder_of(k))}  {s.stem[:8] if not sub else s.parent.parent.name[:8]}{sub}")
        for name, lines in sorted(kinds.items()):
            more = f" +{len(lines) - 5} more" if len(lines) > 5 else ""
            print(f"    {name}: {len(lines)} line(s), e.g. {', '.join(map(str, lines[:5]))}{more}")
    print(f"\n{len(strong)} of {n_files} transcripts contain key-shaped credentials. Only counts and line numbers are shown.")
    if weak and not everything:
        print(f"{len(weak)} more only match password/token assignments (often config examples). Run `scan --all` to list them.")
    return 0


def mask(v, hide=False):
    if isinstance(v, dict):
        return {k: mask(x, hide or k in ("env", "headers") or bool(SECRET.search(k))) for k, x in v.items()}
    if isinstance(v, list):
        return [mask(x, hide) for x in v]
    return "••••" if hide else v


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return {}


def first_prompt(s):
    """First thing the user typed; falls back to the first slash command they ran."""
    command = None
    with s.open(errors="ignore") as f:
        for i, line in enumerate(f):
            if i > 600:
                break
            if '"type":"user"' not in line.replace(" ", ""):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("isMeta"):
                continue
            c = d.get("message", {}).get("content")
            if isinstance(c, list):
                c = next((x.get("text") for x in c if isinstance(x, dict) and x.get("type") == "text"), None)
            if not isinstance(c, str) or not c.strip():
                continue
            c = c.strip()
            if not c.startswith("<"):
                return " ".join(c.split())[:160]
            m = re.search(r"<command-name>(.*?)</command-name>", c)
            if m and command is None:
                a = re.search(r"<command-args>(.*?)</command-args>", c, re.S)
                command = f"{m.group(1)} {a.group(1).strip() if a else ''}".strip()[:160]
    return command


def esc(x):
    return html.escape(str(x), quote=True)


def when(ts):
    t, now = time.localtime(ts), time.localtime()
    if t[:3] == now[:3]:
        return time.strftime("%H:%M", t)
    return time.strftime("%-d %b" if t.tm_year == now.tm_year else "%-d %b %Y", t)


def folder_html(folder):
    s = short(folder)
    parent, _, base = s.rpartition("/")
    return f'<span class=par>{esc(parent + "/") if parent else ""}</span><b>{esc(base or s)}</b>'


def plate_name(folder):
    s = short(folder)
    return s if s in ("~", "/") else s.rstrip("/").rsplit("/", 1)[-1]


ICON = {
    "copy": '<svg viewBox="0 0 16 16" aria-hidden=true><rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 3.5v-.5A1.5 1.5 0 0 0 9 1.5H4A1.5 1.5 0 0 0 2.5 3v5A1.5 1.5 0 0 0 4 9.5h.5"/></svg>',
    "check": '<svg viewBox="0 0 16 16" aria-hidden=true><path d="M3 8.5l3.2 3L13 4.5"/></svg>',
}

PROFILE_LABEL = {"cc": "cc", "ent": "enterprise", "both": "linked"}


def rack_order(rs):
    order = {"linked": 0, "broken": 1, "split": 2, "single": 3}
    return sorted(rs, key=lambda r: (order[r["state"]], -r["newest"]))


def session_rows(rs, room=None):
    items = []
    for r in rs:
        for n, ss in r["by"].items():
            for s in ss:
                items.append((s, r, "linked" if r["state"] == "linked" else n))
    items.sort(key=lambda x: active(x[0]), reverse=True)
    out = []
    for s, r, p in items:
        mt = active(s)
        prompt = first_prompt(s)
        can = can_resume(r["key"]) if p == "linked" else [p]
        ran = ran_in(s.stem)
        pick = next((n for n in can if n in ran), can[0])
        cmd = lambda exe: f"cd {shlex.quote(r['folder'])} && {exe} --resume {s.stem}"
        chooser = '<span class="prof ghost" aria-hidden=true></span>'  # keeps every copy button in one column
        if len(can) > 1:
            opts = "".join(f'<option value="{esc(n)}" data-cmd="{esc(cmd(n))}"{" selected" if n == pick else ""}>{esc(label(n))}</option>' for n in can)
            chooser = f'<select class=prof aria-label="Profile to resume with">{opts}</select>'
        size = s.stat().st_size
        who = '<span class="badge linked">Linked</span>' if p == "linked" else f'<span class=badge>{esc(label(p))}</span>'
        hay = " ".join([short(r["folder"]), prompt or "", s.stem, "linked" if p == "linked" else label(p)]).lower()
        out.append(
            f'<li class=s data-q="{esc(hay)}" data-ps="{esc(" ".join(can))}" data-p="{esc(p)}" data-k="{r["key"]}" tabindex=0>'
            f'<div class=main>' + (f'<div class=t title="{esc(prompt)}">{esc(prompt)}</div>' if prompt else '<div class="t none">No prompt recorded</div>')
            + f'<div class=sub><span class=path>{folder_html(r["folder"])}</span>'
            + (f'<span class="badge big" title="Resuming loads this whole transcript into context">{size / 1e6:.0f} MB</span>' if size > 5e6 else '')
            + f'</div></div><div class=who>{who}</div>'
            f'<div class=snip><div class=box><code>{esc(pick)} --resume {s.stem}</code>'
            f'<button class=copy type=button data-cmd="{esc(cmd(pick))}" data-label="{esc(label(pick))}" aria-label="Copy the resume command">'
            f'<span class=i-copy>{ICON["copy"]}</span><span class=i-check>{ICON["check"]}</span></button></div>{chooser}</div>'
            f'<time datetime="{time.strftime("%Y-%m-%dT%H:%M", time.localtime(mt))}" title="{time.strftime("%Y-%m-%d %H:%M", time.localtime(mt))}">{when(mt)}</time>'
            f'</li>')
    return "".join(out), len(items)


def folder_rows(ordered):
    out = []
    text = {"linked": "Linked", "split": "Split", "single": "One profile", "broken": "Link broken"}
    for r in ordered:
        st = r["state"]
        n_all = sum(len(v) for v in r["by"].values())
        if st == "linked":
            tags = '<span class=note>All profiles</span>'  # the green dot already says linked; colour once per row
        else:
            tags = "".join(f'<span class=badge>{esc(label(n))} · {len(ss)}</span>' for n, ss in r["by"].items() if ss)
        out.append(
            f'<tr class=frow tabindex=0 data-k="{r["key"]}" data-name="{esc(plate_name(r["folder"]))}" title="{esc(short(r["folder"]))}">'
            f'<td><span class=path>{folder_html(r["folder"])}</span></td>'
            f'<td><span class=st><span class="dot {st}"></span>{text[st]}</span></td>'
            f'<td><div class=tags>{tags}</div></td>'
            f'<td class=num>{n_all}</td><td class=num><time datetime="{time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(r["newest"]))}" '
            f'title="{time.strftime("%Y-%m-%d %H:%M", time.localtime(r["newest"]))}">{when(r["newest"])}</time></td></tr>')
    return "".join(out)


def memory_html():
    groups = []
    for k in all_keys():
        st = state(k)
        dirs = {n: b / "memory" for n, b in buckets(k).items() if not b.is_symlink() and (b / "memory").is_dir()}
        have = {n: set(files(d)) for n, d in dirs.items()}
        every = set().union(*have.values()) if have else set()
        if not every:
            continue
        differs, same, only = [], [], []
        for f in sorted(every, key=lambda f: (str(f) != "MEMORY.md", str(f))):
            where = [n for n in have if f in have[n]]
            newest = max((dirs[n] / f).stat().st_mtime for n in where)
            if st == "linked":
                same.append((f, "shared", "shared", newest))
            elif len(where) < len(have):
                only.append((f, "only", "only " + ", ".join(label(n) for n in where), newest))
            elif all(filecmp.cmp(dirs[where[0]] / f, dirs[n] / f, shallow=False) for n in where[1:]):
                same.append((f, "same", "same", newest))
            else:
                differs.append((f, "differs", "differs", newest))
        row = lambda f, cls, text, t: (f'<tr class="m-{cls}"><td class=file>{esc(f)}</td><td><span class="mtag m-{cls}">{esc(text)}</span></td>'
                                       f'<td class=num>{when(t)}</td></tr>')
        body = "".join(row(*x) for x in differs + same)
        if only:
            counts = {}
            for x in only:
                counts[x[2]] = counts.get(x[2], 0) + 1
            body += (f'<tr class=foldrow><td colspan=3><details><summary>{" · ".join(f"{c} {t}" for t, c in counts.items())}</summary><table>'
                     + "".join(row(*x) for x in only) + '</table></details></td></tr>')
        folder = folder_of(k)
        lbl = f'<span class=path>{folder_html(folder)}</span>' if folder != k else f'<span class=path><span class=par>unresolved bucket </span><b>{esc(k)}</b></span>'
        n_diff = len(differs)
        groups.append((n_diff, short(folder),
                       f'<details class=mgroup{" open" if n_diff else ""}><summary><h2>{lbl}'
                       + (f'<span class=warn>{n_diff} differ{"s" if n_diff == 1 else ""}, merge before linking</span>' if n_diff else '')
                       + ('<span class=okay>linked, one shared copy</span>' if st == "linked" else f'<span class=okay>{len(every)} files</span>' if not n_diff else '')
                       + f'</h2></summary><table><thead><tr><th>File</th><th>State</th><th class=num>Updated</th></tr></thead>'
                       f'<tbody>{body}</tbody></table></details>'))
    groups.sort(key=lambda g: (-g[0], g[1]))
    return "".join(g[2] for g in groups), sum(g[0] for g in groups), len(groups)


def compare_table(title, per):
    """per: {profile: {item: value}}"""
    ns = list(per)
    items = sorted(set().union(*per.values())) if per else []
    cell = lambda v: f'<span class="pv {"on" if v == "enabled" else "off" if v == "installed" else "yes" if v else "no"}">{v if isinstance(v, str) else "present" if v else "–"}</span>'
    body, n_diff = [], 0
    for it in items:
        vals = [per[n].get(it) for n in ns]
        diff = len({json.dumps(v) for v in vals}) > 1
        n_diff += diff
        body.append(f'<tr{" class=diff" if diff else ""}><td class=file>{esc(it)}</td>' + "".join(f"<td>{cell(v)}</td>" for v in vals) + "</tr>")
    head = "".join(f"<th>{esc(label(n))}</th>" for n in ns)
    return (f'<section class=pgroup><h2>{title}<span class=note>{n_diff} of {len(items)} differ</span></h2>'
            f'<table><thead><tr><th>Name</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></section>')


def profiles_html():
    st = {n: load(d / "settings.json") for n, d in profiles()}
    plug = {n: {p: ("enabled" if st[n].get("enabledPlugins", {}).get(p) else "installed")
                for p in load(d / "plugins" / "installed_plugins.json").get("plugins", {})} for n, d in profiles()}
    skills = {n: {p.name: True for p in (d / "skills").iterdir()} if (d / "skills").is_dir() else {} for n, d in profiles()}
    mcp = {n: {m: True for m in load(mcp_file(n)).get("mcpServers", {})} for n in names()}
    settings = "".join(f'<div><h4>{esc(label(n))}</h4><pre>{esc(json.dumps(mask(s), indent=2))}</pre></div>' for n, s in st.items())
    wide = " wide" if len(names()) > 2 else ""
    return (f'<div class="pgrid{wide}">'
            + compare_table("Plugins", plug) + compare_table("Skills", skills) + compare_table("MCP servers", mcp)
            + f'</div><details class=settings><summary>settings.json, side by side (secrets hidden)</summary><div class=cols>{settings}</div></details>')


def spend_html():
    weeks, by_week, by_folder, unpriced = spend_summary()
    if not weeks:
        return '<p class=note>No token usage recorded yet.</p>'
    cols = spend_columns(by_week)
    head = "".join(f'<th class=num>{esc(label(c) if c != "multiple" else c)}</th>' for c in cols)
    body = "".join(f'<tr><td>{w}</td>' + "".join(f'<td class=num>{fmt_usd(by_week[w].get(c, [0])[0])}</td>' for c in cols)
                   + f'<td class=num>{fmt_tok(sum(v[1] for v in by_week[w].values()))}</td></tr>' for w in weeks)
    top = sorted(by_folder.items(), key=lambda kv: -sum(kv[1].values()))[:8]
    fold = "".join(f'<tr><td>{folder_html(folder_of(k))}</td>' + "".join(f'<td class=num>{fmt_usd(c.get(col))}</td>' for col in cols)
                   + f'<td class=num><b>{fmt_usd(sum(c.values()))}</b></td></tr>' for k, c in top)
    note = f'<p class=note>Not priced: {esc(", ".join(unpriced))}. Add them to PRICES in cs.py.</p>' if unpriced else ''
    return (f'<div class=sgrid><section class=pgroup><h2>By week<span class=note>last {len(weeks)} weeks</span></h2>'
            f'<table><thead><tr><th>Week</th>{head}<th class=num>Tokens</th></tr></thead><tbody>{body}</tbody></table></section>'
            f'<section class=pgroup><h2>Top folders<span class=note>{weeks[0]}</span></h2>'
            f'<table><thead><tr><th>Folder</th>{head}<th class=num>Total</th></tr></thead><tbody>{fold}</tbody></table></section></div>{note}')


def md_inline(t):
    t = esc(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def help_html():
    """HELP.md as page panels: the text before the first ## is the intro, each ## becomes a panel.
    ponytail: renders only what the cheat sheet uses (##, paragraphs, - lists, | tables, `code`, **bold**)."""
    md = Path(__file__).with_name("HELP.md").read_text()
    intro, sections, cur = [], [], None
    for line in md.splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            cur = [line[3:].strip(), []]
            sections.append(cur)
        elif line.strip() != "---":
            (cur[1] if cur else intro).append(line)

    def blocks(lines):
        out, i = [], 0
        while i < len(lines):
            line = lines[i]
            if line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].startswith("|"):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                    i += 1
                head, body = rows[0], [r for r in rows[2:]]
                out.append("<table><thead><tr>" + "".join(f"<th>{md_inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                           + "".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</tbody></table>")
            elif line.startswith("- "):
                items = []
                while i < len(lines) and lines[i].startswith("- "):
                    items.append(f"<li>{md_inline(lines[i][2:])}</li>")
                    i += 1
                out.append("<ul>" + "".join(items) + "</ul>")
            elif line.strip():
                para = []
                while i < len(lines) and lines[i].strip() and not lines[i].startswith(("|", "- ")):
                    para.append(lines[i].strip())
                    i += 1
                out.append(f"<p>{md_inline(' '.join(para))}</p>")
            else:
                i += 1
        return "".join(out)

    panels = "".join(f'<section class="pgroup hcard"><h2>{md_inline(t)}</h2><div class=hbody>{blocks(body)}</div></section>' for t, body in sections)
    return f'<div class=hintro>{blocks(intro)}</div><div class=hgrid>{panels}</div>'


def browser():
    rs = rows()
    ordered = rack_order(rs)
    sess, n_sess = session_rows(rs)
    mem, n_memdiff, n_memfolders = memory_html()
    ns = names()
    fill = {
        "SESSIONS": sess, "FOLDERS": folder_rows(ordered), "MEMORY": mem, "PROFILES": profiles_html(),
        "SPEND": spend_html(), "HELP": help_html(),
        "N_SESSIONS": str(n_sess), "N_FOLDERS": str(len(rs)),
        "N_LINKED": str(sum(r["state"] == "linked" for r in rs)), "N_SPLIT": str(sum(r["state"] == "split" for r in rs)),
        "N_MEMDIFF": str(n_memdiff), "N_MEMFOLDERS": str(n_memfolders), "N_PROFILES": str(len(ns)),
        "MEM_BADGE": f'<span class="n warn">{n_memdiff}</span>' if n_memdiff else "",
        "GENERATED": time.strftime("%-d %b %Y, %H:%M"), "FROM": esc(label(current_profile())),
        "PROFILE_OPTIONS": "".join(f'<option value="{esc(n)}">{esc(label(n))}</option>' for n in ns),
    }
    page = (Path(__file__).with_name("page.html")).read_text()
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m.group(1)], page)  # one pass: data can't trigger a placeholder
    out = Path(os.environ.get("TMPDIR", "/tmp")) / "claude-sync.html"
    out.write_text(scrub(page))
    out.chmod(0o600)
    if not os.environ.get("CS_NO_OPEN"):
        open_url(out)
    print(f"opened {out}")
    return 0


# ---------------------------------------------------------------- spend

# $ per million tokens: input, output, 5-minute cache write, cache read.
# Anthropic first-party list prices (Nov 2026). Bedrock bills separately and its rates can
# differ, so totals are an ESTIMATE: edit these to match your AWS bill.
# ponytail: Haiku 5.5's >100K-prompt tier ($0.50/$2.50) is ignored.
PRICES = {
    "claude-fable-5-2": (8, 40, 10, 0.20),
    "claude-fable-5-1": (10, 50, 12.5, 0.25),
    "claude-fable-5": (10, 50, 12.5, 1.00),
    "claude-opus-5-5": (4, 20, 5, 0.20),
    "claude-opus-5": (5, 25, 6.25, 0.50),
    "claude-opus-4-8": (5, 25, 6.25, 0.50),
    "claude-opus-4-7": (5, 25, 6.25, 0.50),
    "claude-opus-4-6": (5, 25, 6.25, 0.50),
    "claude-sonnet-5-5": (2, 10, 2.5, 0.10),
    "claude-sonnet-5": (2, 10, 2.5, 0.20),
    "claude-sonnet-4-6": (3, 15, 3.75, 0.30),
    "claude-sonnet-4-5": (3, 15, 3.75, 0.30),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-haiku-4-5": (1, 5, 1.25, 0.10),
}
USAGE_CACHE = CONFIG / "cache" / "usage.json"


def price_for(model):
    m = re.sub(r"^(?:[a-z]{2,6}\.)?(?:anthropic\.)?", "", model or "")  # us. / global. and anthropic. prefixes
    m = re.sub(r"(?:-v\d+(?::\d+)?|-\d{8})+$", "", m)                    # -20251001, -v1:0
    return PRICES.get(m)


def cost(model, t):
    p = price_for(model)
    return None if p is None else (t[0] * p[0] + t[1] * p[1] + t[2] * p[2] + t[3] * p[3]) / 1e6


def ran_in(sid):
    """Which profiles ran a session: each keeps session-env/<id> for the sessions it started or resumed."""
    return {n for n, d in profiles() if (d / "session-env" / sid).exists()}


def session_usage(s):
    """{week: {model: [input, output, cache_write, cache_read]}} for one transcript.
    Claude Code writes one line per content block with the same usage repeated, so dedupe by message id."""
    seen, out = set(), {}
    with s.open(errors="ignore") as f:
        for line in f:
            if '"usage"' not in line or '"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message") or {}
            u, mid = m.get("usage"), m.get("id") or d.get("requestId") or d.get("uuid")
            if not isinstance(u, dict) or mid in seen:
                continue
            seen.add(mid)
            try:
                ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
            except (KeyError, ValueError, AttributeError):
                continue
            week = ts.astimezone().strftime("%G-W%V")
            if m.get("model") == "<synthetic>":  # placeholder messages Claude Code writes itself; never billed
                continue
            t = out.setdefault(week, {}).setdefault(m.get("model") or "?", [0, 0, 0, 0])
            t[0] += u.get("input_tokens") or 0
            t[1] += u.get("output_tokens") or 0
            t[2] += u.get("cache_creation_input_tokens") or 0
            t[3] += u.get("cache_read_input_tokens") or 0
    return out


def all_transcripts():
    """(profile, bucket key, transcript path) for every session and subagent file; linked buckets once."""
    for k in all_keys():
        for n, b in buckets(k).items():
            if b.is_dir() and not b.is_symlink():
                for s in sorted(b.rglob("*.jsonl")):
                    yield n, k, s


def usage_table():
    """Rows of (who, folder key, week, model, [tokens]). who: the profile that ran it, 'multiple',
    or 'unknown' for a shared bucket with no record of who ran it. Cached per file by (mtime, size)."""
    try:
        cache = json.loads(USAGE_CACHE.read_text())
    except (OSError, ValueError):
        cache = {}
    fresh, rows_ = {}, []
    for n, k, s in all_transcripts():
        st = s.stat()
        sig = [st.st_mtime, st.st_size]
        hit = cache.get(str(s))
        usage = hit["usage"] if hit and hit["sig"] == sig else session_usage(s)
        fresh[str(s)] = {"sig": sig, "usage": usage}
        sid = s.parent.parent.name if s.parent.name == "subagents" else s.stem
        ran = ran_in(sid)
        shared = n == owner_name() and "linked" in link_states(k).values()
        who = ran.pop() if len(ran) == 1 else "multiple" if ran else ("unknown" if shared else n)
        for week, models in usage.items():
            for model, t in models.items():
                rows_.append((who, k, week, model, t))
    USAGE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    USAGE_CACHE.write_text(json.dumps(fresh))
    return rows_


def spend_summary(weeks=6):
    rows_ = usage_table()
    all_weeks = sorted({r[2] for r in rows_}, reverse=True)[:weeks]
    by_week = {w: {} for w in all_weeks}
    by_folder, unpriced = {}, set()
    this_week = all_weeks[0] if all_weeks else None
    for label, k, week, model, t in rows_:
        c = cost(model, t)
        if c is None:
            unpriced.add(model)
            c = 0.0
        if week in by_week:
            cell = by_week[week].setdefault(label, [0.0, 0])
            cell[0] += c
            cell[1] += sum(t)
        if week == this_week:
            f = by_folder.setdefault(k, {})
            f[label] = f.get(label, 0.0) + c
    return all_weeks, by_week, by_folder, sorted(unpriced)


def spend():
    weeks, by_week, by_folder, unpriced = spend_summary()
    cols = spend_columns(by_week)
    print("Estimated spend (Anthropic list prices; your Bedrock bill may differ)\n")
    print(f"{'week':<10} " + " ".join(f"{label(c) if c != 'multiple' else c:>11}" for c in cols) + f" {'tokens':>8}")
    for w in weeks:
        c = by_week[w]
        tok = sum(v[1] for v in c.values())
        print(f"{w:<10} " + " ".join(f"{fmt_usd(c.get(col, [0])[0]):>11}" for col in cols) + f" {fmt_tok(tok):>8}")
    if weeks:
        print(f"\nTop folders in {weeks[0]}:")
        top = sorted(by_folder.items(), key=lambda kv: -sum(kv[1].values()))[:8]
        for k, c in top:
            parts = ", ".join(f"{label(n) if n != 'multiple' else n} {fmt_usd(v)}" for n, v in sorted(c.items()) if v >= 0.005)
            print(f"  {fmt_usd(sum(c.values())):>9}  {short(folder_of(k))}  ({parts})")
    print("\n'multiple' = sessions resumed in more than one profile, so the split between accounts is unknown.")
    if unpriced:
        print(f"Not priced (add to PRICES in cs.py): {', '.join(unpriced)}")
    return 0


def fmt_usd(v):
    return "–" if not v else f"${v:,.2f}"


def fmt_tok(n):
    return f"{n / 1e9:.1f}B" if n >= 1e9 else f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}k"


# ---------------------------------------------------------------- tidy

ARCHIVE = CONFIG / "archive"


def is_empty_session(s):
    """No prompt typed (only slash commands, interruptions or nothing) and almost no replies."""
    replies = 0
    with s.open(errors="ignore") as f:
        for i, line in enumerate(f):
            if i > 2000:
                return False
            if '"type":"assistant"' in line.replace(" ", ""):
                replies += 1
                if replies >= 4:
                    return False
                continue
            if '"type":"user"' not in line.replace(" ", ""):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("isMeta"):
                continue
            c = d.get("message", {}).get("content")
            if isinstance(c, list):
                if any(isinstance(x, dict) and x.get("type") == "image" for x in c):
                    return False  # an image-only prompt is a real prompt
                c = next((x.get("text") for x in c if isinstance(x, dict) and x.get("type") == "text"), None)
            if isinstance(c, str) and c.strip() and not c.lstrip().startswith(("<", "[Request interrupted")):
                return False
    return True


def tidy(apply=False):
    cutoff = time.time() - 3600  # never touch a session used in the last hour
    found = [(n, k, s) for n, k, s in all_transcripts()
             if s.parent.name != "subagents" and active(s) <= cutoff and is_empty_session(s)]
    for n, k, s in found:
        size = s.stat().st_size
        text = scrub(first_prompt(s) or "no prompt")[:50]
        print(f"{'archive' if apply else 'would archive'}  {s.stem[:8]}  {short(folder_of(k))}  {size // 1024}KB  {text}")
        if apply:
            dest = ARCHIVE / n / k  # by profile name: two config dirs can share a basename
            dest.mkdir(parents=True, exist_ok=True)
            for item in (s, s.with_suffix("")):  # <id>/ holds subagent transcripts
                if item.exists():
                    target, i = dest / item.name, 1
                    while target.exists():  # never overwrite an earlier archive
                        target, i = dest / f"{item.stem}.{i}{item.suffix}", i + 1
                    shutil.move(str(item), str(target))
    if not found:
        print("nothing to tidy")
    elif apply:
        print(f"\n{len(found)} archived to {ARCHIVE}. Move a file back into its project folder to restore it.")
    else:
        print(f"\n{len(found)} empty sessions (no prompt typed, under 4 replies). Run `tidy --apply` to archive them.")
    return 0


# ---------------------------------------------------------------- mirror

def mirror(apply=False):
    """Share skills across every profile with symlinks (same as cs itself); report plugin and MCP drift."""
    sk = {n: {p.name: p for p in (d / "skills").iterdir()} if (d / "skills").is_dir() else {} for n, d in profiles()}
    acted = 0
    for skill in sorted(set().union(*sk.values())):
        have = {n: sk[n][skill] for n in sk if skill in sk[n]}
        sources = {p.resolve() for p in have.values()}
        if len(sources) > 1:
            print(f"differs      {skill}  (separate copies in {', '.join(label(n) for n in have)}; left alone)")
            continue
        missing = [n for n in names() if n not in have]
        if not missing:
            continue
        print(f"{'linked' if apply else 'would link'}  {skill}  into {', '.join(label(n) for n in missing)}")
        acted += 1
        if apply:
            for n in missing:
                (config_dir(n) / "skills").mkdir(parents=True, exist_ok=True)
                (config_dir(n) / "skills" / skill).symlink_to(next(iter(sources)))
    env = lambda n: "" if config_dir(n) == OWNER else f"CLAUDE_CONFIG_DIR={short(str(config_dir(n)))} "
    st = {n: load(d / "settings.json") for n, d in profiles()}
    plugins = {n: set(load(d / "plugins" / "installed_plugins.json").get("plugins", {})) for n, d in profiles()}
    for p in sorted(set().union(*plugins.values())):
        for n in names():
            if p not in plugins[n]:
                print(f"plugin       {p} is missing in {label(n)}:  {env(n)}claude plugin install {p}")
        on = {n for n in names() if p in plugins[n] and st[n].get("enabledPlugins", {}).get(p)}
        inst = {n for n in names() if p in plugins[n]}
        if on and on != inst:
            print(f"plugin       {p} is enabled only in {', '.join(label(n) for n in names() if n in on)}")
    mcp = {n: set(load(mcp_file(n)).get("mcpServers", {})) for n in names()}
    for m in sorted(set().union(*mcp.values())):
        for n in names():
            if m not in mcp[n]:
                print(f"mcp          {m} is missing in {label(n)} (copy it with `{env(n)}claude mcp add ...`)")
    if not apply and acted:
        print(f"\nRun `mirror --apply` to link {acted} skill(s). Plugins and MCP servers are listed, not changed.")
    return 0


# ---------------------------------------------------------------- redact

def redact_targets():
    for n, k, s in all_transcripts():
        yield s
    for _, d in profiles():
        if (d / "history.jsonl").is_file():
            yield d / "history.jsonl"
        if (d / "paste-cache").is_dir():
            yield from sorted(p for p in (d / "paste-cache").rglob("*") if p.is_file())


def redact_file(path, apply):
    """Replace key-shaped credentials in one file. Returns ({kind: count}, lines left as-is).
    Rewrites atomically (line endings kept), and only when apply is set and something matched."""
    raw = path.read_bytes().decode("utf-8", "surrogateescape")
    if not CREDENTIAL.search(raw):
        return {}, 0
    strong = [(n, rx) for n, rx in KIND_RE if n not in NOISY]
    counts, out, broken = {}, [], 0
    for line in raw.split("\n"):  # \r stays inside the line, so CRLF survives
        new = line
        for name, rx in strong:
            new, n = rx.subn("[redacted]", new)
            if n:
                counts[name] = counts.get(name, 0) + n
        if new != line and path.suffix == ".jsonl" and line.strip():
            try:
                json.loads(new)
            except ValueError:
                new, broken = line, broken + 1  # keep the line rather than corrupt the transcript
        out.append(new)
    if counts and apply:
        target = path.resolve()
        tmp = target.with_name(f".{target.name}.cs-redact")
        tmp.write_bytes("\n".join(out).encode("utf-8", "surrogateescape"))
        os.chmod(tmp, target.stat().st_mode & 0o777)
        os.replace(tmp, target)
    return counts, broken


def redact(apply=False):
    """Replace key-shaped credentials with [redacted] in transcripts, prompt history and paste cache.
    No backup on purpose: a backup would keep the secret on disk. Dry run unless apply."""
    recent = time.time() - 120
    total, files_hit, skipped = 0, 0, []
    for path in redact_targets():
        if path.stat().st_mtime > recent:
            skipped.append(path)  # possibly being written right now
            continue
        counts, broken = redact_file(path, apply)
        if not counts:
            continue
        files_hit += 1
        total += sum(counts.values())
        what = ", ".join(f"{n} ×{c}" for n, c in sorted(counts.items()))
        print(f"{'redacted' if apply else 'would redact'}  {short(str(path))}  {what}" + (f"  ({broken} line(s) left as-is)" if broken else ""))
    for p in skipped:
        if CREDENTIAL.search(p.read_text(errors="ignore")):
            print(f"skipped       {short(str(p))}  (in use; run again later)")
    verb = "Redacted" if apply else "Would redact"
    print(f"\n{verb} {total} value(s) in {files_hit} file(s). Password/token assignments are left alone (mostly config examples).")
    if not apply and files_hit:
        print("This cannot be undone and keeps no backup. Run `redact --apply` to do it. Rotating the keys is still the real fix.")
    return 0


HOOK_CMD = f"python3 {shlex.quote(str(Path(__file__).resolve()))} redact-hook"


def is_our_hook(cmd):
    return cmd.endswith("cs.py redact-hook") or cmd.endswith("cs.py' redact-hook")


def redact_hook():
    """SessionEnd hook: redact the session that just ended (+ its subagents) and, when no other session
    is writing to it, this profile's prompt history. Reads the hook's JSON on stdin. Never fails."""
    try:
        data = json.load(sys.stdin)
        t = Path(str(data.get("transcript_path") or "")).expanduser().resolve()
        roots = [(d / "projects").resolve() for _, d in profiles()]
        if not t.is_file() or t.suffix != ".jsonl" or not any(t.is_relative_to(r) for r in roots):
            return 0  # only ever touch transcripts that live in a profile's projects folder
        cfg = Path(os.environ.get("CLAUDE_CONFIG_DIR", OWNER)).expanduser()
        paths = [t, *sorted(t.with_suffix("").glob("subagents/*.jsonl"))]
        hist = cfg / "history.jsonl"
        if hist.is_file() and time.time() - hist.stat().st_mtime > 10:
            paths.append(hist)  # another live session appends here; skip it while it's busy
        n = 0
        for p in paths:
            try:
                n += sum(redact_file(p, True)[0].values())
            except OSError:
                pass
        if n:
            print(f"claude-sync: redacted {n} credential-shaped value(s) from this session", file=sys.stderr)
    except Exception:  # a hook must never break the user's session exit
        pass
    return 0


def hooks_cmd(args):
    """install | remove | status the SessionEnd auto-redact hook in every profile's settings.json."""
    sub = args[0] if args else "status"
    if sub not in ("install", "remove", "status"):
        print("usage: cs.py hooks install|remove|status", file=sys.stderr)
        return 1
    for n, d in profiles():
        f = d / "settings.json"
        try:
            s = json.loads(f.read_text()) if f.is_file() else {}
        except (OSError, ValueError):
            print(f"{label(n):<12} skipped: {short(f)} isn't valid JSON (fix it with /cs settings)")
            continue
        ends = s.get("hooks", {}).get("SessionEnd", [])
        ours = [h.get("command", "") for e in ends for h in e.get("hooks", []) if is_our_hook(h.get("command", ""))]
        has = HOOK_CMD in ours
        stale = [c for c in ours if c != HOOK_CMD]  # left by an older install or a moved plugin folder
        change = (sub == "install" and (not has or stale)) or (sub == "remove" and ours)
        if change:
            kept = [{**e, "hooks": [h for h in e.get("hooks", []) if not is_our_hook(h.get("command", ""))]} for e in ends]
            kept = [e for e in kept if e["hooks"]]
            if sub == "install":
                kept.append({"hooks": [{"type": "command", "command": HOOK_CMD, "timeout": 60}]})
            if kept:
                s.setdefault("hooks", {})["SessionEnd"] = kept
            else:
                s.get("hooks", {}).pop("SessionEnd", None)
                if not s.get("hooks"):
                    s.pop("hooks", None)
            backup_settings(n, f)
            write_json_atomic(f, s)
        on = (has or bool(stale)) if not change else sub == "install"
        note = "  (changed)" if change else (f"  (STALE path: {stale[0]}; run `hooks install` to fix)" if stale and sub == "status" else "")
        print(f"{label(n):<12} auto-redact {'on' if on else 'off'}{note}")
    return 0


# ---------------------------------------------------------------- settings editor

def settings_server(open_browser=True, idle_minutes=30):
    """Local editor for both profiles' settings.json. 127.0.0.1 only, random port, secret URL token,
    Host and Origin checked, JSON validated, previous file backed up, atomic write."""
    import secrets, threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    files = {n: d / "settings.json" for n, d in profiles()}
    token = secrets.token_urlsafe(24)
    last = [time.time()]
    srv = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    origin = f"http://127.0.0.1:{srv.server_address[1]}"

    def page():
        data = {"order": names(), "labels": {n: label(n) for n in names()},
                "files": {n: {"path": short(str(p)), "text": p.read_text() if p.is_file() else "{}\n"} for n, p in files.items()}}
        blob = json.dumps(data).replace("</", "<\\/")
        return Path(__file__).with_name("settings.html").read_text().replace("{{TOKEN}}", token).replace("{{DATA}}", blob)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json"):
            b = body.encode() if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(b)

        def allowed(self):
            return self.headers.get("Host") == origin[len("http://"):]  # blocks DNS rebinding

        def do_GET(self):
            last[0] = time.time()
            if not self.allowed() or self.path != f"/{token}":
                return self.send(404, '{"error":"not found"}')
            self.send(200, page(), "text/html; charset=utf-8")

        def do_POST(self):
            last[0] = time.time()
            if not self.allowed() or self.headers.get("Origin") != origin or self.headers.get("X-CS-Token") != token:
                return self.send(403, '{"error":"forbidden"}')
            if self.path == "/done":
                self.send(200, '{"ok":true}')
                return threading.Thread(target=srv.shutdown, daemon=True).start()
            if self.path != "/save":
                return self.send(404, '{"error":"not found"}')
            try:
                req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length", 0)), 1 << 20))))
                target, text = files[req["profile"]], req["text"]
                if not isinstance(json.loads(text), dict):
                    raise ValueError("settings must be a JSON object")
            except (KeyError, TypeError, ValueError) as err:
                return self.send(400, json.dumps({"error": f"not saved: {err}"}))
            backup = backup_settings(req["profile"], target)
            write_json_atomic(target, text)
            self.send(200, json.dumps({"ok": True, "backup": short(backup) if backup else None}))

    srv.RequestHandlerClass = Handler

    def watchdog():
        while True:
            time.sleep(15)
            if time.time() - last[0] > idle_minutes * 60:
                return srv.shutdown()
    threading.Thread(target=watchdog, daemon=True).start()
    url = f"{origin}/{token}"
    print(f"settings editor: {url}\n(stops when you press Done, or after {idle_minutes} idle minutes)", flush=True)
    if open_browser:
        open_url(url)
    srv.serve_forever()
    print("settings editor stopped", flush=True)
    return 0


# ---------------------------------------------------------------- profiles

@lru_cache(maxsize=None)
def profiles():
    """[(name, config dir)] with the owner (~/.claude) first. Read from ~/.config/claude-sync/profiles.json.
    A profile whose dir resolves to one already listed is skipped (it would merge a bucket into itself)."""
    reg = load(REGISTRY).get("profiles") or DEFAULT_PROFILES
    out, seen = [], set()
    for p in sorted(reg, key=lambda p: Path(p["dir"]).expanduser() != OWNER):
        d = Path(p["dir"]).expanduser()
        r = d.resolve()
        if r in seen:
            print(f"claude-sync: ignoring profile {p['name']}: {d} is the same directory as another profile", file=sys.stderr)
            continue
        seen.add(r)
        out.append((p["name"], d))
    return out


def names():
    return [n for n, _ in profiles()]


def owner_name():
    return profiles()[0][0]


def label(name):
    """Short display name: cc-enterprise -> enterprise; the owner keeps its name."""
    return name if name == owner_name() else re.sub(r"^cc-", "", name)


def config_dir(name):
    return dict(profiles())[name]


def buckets(k):
    return {n: d / "projects" / k for n, d in profiles()}


def link_states(k):
    """Per other profile: linked (resolves to the owner's bucket, by symlink or any other route),
    broken (symlink elsewhere), own (a real separate bucket) or none."""
    o, others = pair(k)
    o_res = o.resolve() if o.exists() else None
    out = {}
    for n, b in others.items():
        if b.exists() and o_res is not None and b.resolve() == o_res:
            out[n] = "linked"
        elif b.is_symlink():
            out[n] = "broken"
        else:
            out[n] = "own" if b.is_dir() else "none"
    return out


def mcp_file(name):
    return HOME / ".claude.json" if config_dir(name) == OWNER else config_dir(name) / ".claude.json"


def spend_columns(by_week):
    seen = {c for cells in by_week.values() for c in cells}
    return [n for n in names() if n in seen or n == owner_name()] + [c for c in ("multiple", "unknown") if c in seen]


AUTHS = ("subscription", "api-key", "bedrock")


UNSET = {  # env a launcher clears so another profile's auth can't leak in
    "subscription": "ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN CLAUDE_CODE_USE_BEDROCK CLAUDE_CODE_USE_VERTEX AWS_BEARER_TOKEN_BEDROCK AWS_PROFILE",
    "api-key": "ANTHROPIC_AUTH_TOKEN CLAUDE_CODE_USE_BEDROCK CLAUDE_CODE_USE_VERTEX AWS_BEARER_TOKEN_BEDROCK AWS_PROFILE",
    "bedrock": "ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN CLAUDE_CODE_USE_VERTEX",
}


def registry():
    reg = load(REGISTRY)
    if not reg.get("profiles"):
        reg = {"profiles": [dict(p) for p in DEFAULT_PROFILES]}
    return reg


def save_registry(reg):
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(reg, indent=2) + "\n")
    profiles.cache_clear()


def launcher(p):
    """zsh function for a generated profile. Secrets are read from Keychain at launch, never stored here.
    Every value is validated to a safe character set, so nothing can inject shell code."""
    for field in ("name", "dir", "region", "aws_profile", "keychain", "aws_keys"):
        v = p.get(field)
        if v is not None and (not SAFE_ARG.fullmatch(v.replace("~", "", 1)) or v.startswith("-")):
            raise ValueError(f"unsafe {field}: {v!r}")
    n, d = p["name"], p["dir"].replace("~", "$HOME", 1)
    unset = " ".join(f"-u {v}" for v in UNSET[p["auth"]].split())
    if p["auth"] == "subscription":
        return f'{n}() {{\n  env {unset} CLAUDE_CONFIG_DIR="{d}" claude "$@"\n}}'
    if p["auth"] == "api-key":
        svc = p["keychain"]
        return (f'{n}() {{\n  local key\n  key=$({secret_get(svc)} 2>/dev/null) || {{\n'
                f'    echo "No \'{svc}\' in the secret store. Add it: {missing_hint(svc)}" >&2\n    return 1\n  }}\n'
                f'  env {unset} CLAUDE_CONFIG_DIR="{d}" ANTHROPIC_API_KEY="$key" claude "$@"\n}}')
    region = f'AWS_REGION="{p["region"]}"'
    if p.get("aws_keys"):
        kid, sec = aws_key_svcs(p["aws_keys"])
        return (f'{n}() {{\n  local akid skey\n  akid=$({secret_get(kid)} 2>/dev/null) && skey=$({secret_get(sec)} 2>/dev/null) || {{\n'
                f'    echo "AWS access key not found in the secret store. Add both: {missing_hint(kid)}  and  {missing_hint(sec)}" >&2\n    return 1\n  }}\n'
                f'  env {unset} -u AWS_PROFILE -u AWS_BEARER_TOKEN_BEDROCK -u AWS_SESSION_TOKEN CLAUDE_CONFIG_DIR="{d}" CLAUDE_CODE_USE_BEDROCK=1 {region} '
                f'AWS_ACCESS_KEY_ID="$akid" AWS_SECRET_ACCESS_KEY="$skey" claude "$@"\n}}')
    if p.get("keychain"):
        svc = p["keychain"]
        return (f'{n}() {{\n  local token\n  token=$({secret_get(svc)} 2>/dev/null) || {{\n'
                f'    echo "No \'{svc}\' in the secret store. Add it: {missing_hint(svc)}" >&2\n    return 1\n  }}\n'
                f'  env {unset} -u AWS_PROFILE CLAUDE_CONFIG_DIR="{d}" CLAUDE_CODE_USE_BEDROCK=1 {region} AWS_BEARER_TOKEN_BEDROCK="$token" claude "$@"\n}}')
    return (f'{n}() {{\n  env {unset} -u AWS_BEARER_TOKEN_BEDROCK CLAUDE_CONFIG_DIR="{d}" CLAUDE_CODE_USE_BEDROCK=1 {region} '
            f'AWS_PROFILE="{p["aws_profile"]}" claude "$@"\n}}')


def zshrc_problem():
    """Why the claude-sync block in ~/.zshrc can't be safely rewritten, or None."""
    text = ZSHRC.read_text() if ZSHRC.exists() else ""
    starts, ends = text.count(BLOCK_START), text.count(BLOCK_END)
    if (starts, ends) not in ((0, 0), (1, 1)) or (starts and text.index(BLOCK_START) > text.index(BLOCK_END)):
        return (f"~/.zshrc has a damaged claude-sync block ({starts} start / {ends} end markers). "
                f"Fix or delete the lines between `{BLOCK_START}` and `{BLOCK_END}` by hand, then rerun.")
    return None


def write_launchers(reg):
    """Rewrite only the claude-sync block in ~/.zshrc. Refuses (changes nothing) when the markers are
    missing one half, out of order or repeated, so a hand edit can never cost the user their own lines."""
    gen = [p for p in reg["profiles"] if p.get("launcher") == "generated"]
    problem = zshrc_problem()
    if problem:
        raise SystemExit(problem)
    text = ZSHRC.read_text() if ZSHRC.exists() else ""
    starts = text.count(BLOCK_START)
    block = "\n\n".join([BLOCK_START, "# Generated by claude-sync (`cs.py profile ...`). Edit profiles there, not here."]
                        + [launcher(p) for p in gen] + [BLOCK_END]) if gen else ""
    if starts:
        a, b = text.index(BLOCK_START), text.index(BLOCK_END) + len(BLOCK_END)
        new = text[:a].rstrip("\n") + ("\n\n" + block if block else "") + text[b:]
        if not new.endswith("\n"):
            new += "\n"
    elif block:
        new = text + ("\n" if text and not text.endswith("\n") else "") + "\n" + block + "\n"
    else:
        return  # nothing generated and no block: leave the file alone
    if new != text:
        if ZSHRC.exists():
            stamp = time.strftime("%Y%m%d-%H%M%S")
            BACKUPS.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ZSHRC, BACKUPS / f"{ZSHRC.name}-{stamp}")
            for old in sorted(BACKUPS.glob(f"{ZSHRC.name}-2*"))[:-5]:
                old.unlink()
        (ZSHRC.resolve() if ZSHRC.is_symlink() else ZSHRC).write_text(new)


def profile_cmd(args):
    sub = args[0] if args else "list"
    reg = registry()
    if sub == "list":
        for n, d in profiles():
            p = next((x for x in reg["profiles"] if x["name"] == n), {})
            linked = sum(1 for k in all_keys() if n != owner_name() and (d / "projects" / k).is_symlink())
            extra = p.get("region") or ""
            print(f"{n:<16} {label(n):<12} {short(str(d)):<26} {p.get('auth', '?'):<13} {extra:<10} "
                  f"{'owner' if n == owner_name() else f'{linked} linked folders'}  ({p.get('launcher', 'manual')} launcher)")
        return 0
    if sub == "add":
        return profile_add(args[1:], reg)
    if sub == "check":
        return profile_check(args[1] if len(args) > 1 else None)
    if sub == "remove" and len(args) > 1:
        n = args[1]
        p = next((x for x in reg["profiles"] if x["name"] == n), None)
        if not p or Path(p["dir"]).expanduser() == OWNER:
            print(f"can't remove {n}: {'it owns the shared buckets' if p else 'no such profile'}", file=sys.stderr)
            return 1
        reg["profiles"].remove(p)
        save_registry(reg)
        write_launchers(reg)
        print(f"removed {n} from claude-sync" + (" and its launcher from ~/.zshrc" if p.get("launcher") == "generated" else "")
              + f". Its files are still in {p['dir']}; delete them yourself if you want them gone.")
        return 0
    print("usage: cs.py profile list | add <name> --auth subscription|api-key|bedrock [--region R] "
          "[--aws-profile P | --keychain SERVICE] | remove <name>", file=sys.stderr)
    return 1


def preflight(auth, keychain=None, aws_profile=None):
    """Everything a new profile needs on this machine, checked BEFORE anything is written.
    Returns a list of problems (empty = good to go)."""
    bad = []
    if not shutil.which("claude"):
        bad.append("`claude` isn't on your PATH, so the launcher couldn't start anything. Install Claude Code first.")
    if keychain:
        tool = "security" if MAC else "secret-tool"
        if not shutil.which(tool):
            bad.append(f"`{tool}` isn't installed, so the key can't be stored." +
                       ("" if MAC else " Install it (Debian/Ubuntu: `sudo apt install libsecret-tools`; Fedora: `sudo dnf install libsecret`), then run this again."))
    if aws_profile and not shutil.which("aws"):
        bad.append("the AWS CLI (`aws`) isn't installed, which AWS-profile logins need.")
    rc = ZSHRC if ZSHRC.exists() else ZSHRC.parent
    if not os.access(rc, os.W_OK):
        bad.append(f"{short(str(ZSHRC))} isn't writable, so the launcher can't be added.")
    return bad


def profile_add(args, reg):
    import argparse
    ap = argparse.ArgumentParser(prog="cs.py profile add")
    ap.add_argument("name")
    ap.add_argument("--auth", required=True, choices=AUTHS)
    ap.add_argument("--region")
    ap.add_argument("--aws-profile")
    ap.add_argument("--keychain")
    ap.add_argument("--aws-keys", action="store_true", help="AWS access key + secret kept in Keychain / the system keyring")
    ap.add_argument("--dir")
    a = ap.parse_args(args)
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", a.name):
        print("name: lowercase letters, digits and dashes, e.g. cc-max", file=sys.stderr)
        return 1
    if any(p["name"] == a.name for p in reg["profiles"]):
        print(f"{a.name} already exists", file=sys.stderr)
        return 1
    if shutil.which(a.name) or (ZSHRC.exists() and re.search(rf"^\s*{re.escape(a.name)}\s*\(\)", ZSHRC.read_text(), re.M)):
        print(f"`{a.name}` is already a command or shell function; pick another name", file=sys.stderr)
        return 1
    if a.auth == "bedrock" and (not a.region or sum(map(bool, (a.aws_profile, a.keychain, a.aws_keys))) != 1):
        print("bedrock needs --region and exactly one of --aws-profile, --keychain (a bearer token's Keychain service) or --aws-keys (access key + secret in the keyring)", file=sys.stderr)
        return 1
    for field in ("region", "aws_profile", "keychain", "dir"):
        v = getattr(a, field)
        if v is not None and (not SAFE_ARG.fullmatch(v.replace("~", "", 1)) or v.startswith("-")):
            print(f"--{field.replace('_', '-')}: only letters, digits and . _ @ : / + - are allowed", file=sys.stderr)
            return 1
    problems = preflight(a.auth, a.keychain or (f"claude-sync-{a.name}" if a.auth == "api-key" or a.aws_keys else None), a.aws_profile)
    if problems:
        print("Nothing was changed. Fix this first:", file=sys.stderr)
        for m in problems:
            print(f"  - {m}", file=sys.stderr)
        return 1
    d = Path(a.dir).expanduser() if a.dir else HOME / f".claude-{re.sub(r'^cc-', '', a.name)}"
    if zshrc_problem():
        print(zshrc_problem(), file=sys.stderr)
        return 1
    if any(d.resolve() == pd.resolve() for _, pd in profiles()):
        print(f"{short(d)} is already another profile's config dir", file=sys.stderr)
        return 1
    if d.exists() and any(d.iterdir()):
        print(f"{short(str(d))} already exists and isn't empty; pass --dir to choose another", file=sys.stderr)
        return 1
    p = {"name": a.name, "dir": short(str(d)), "auth": a.auth, "launcher": "generated"}
    if a.auth == "api-key":
        p["keychain"] = a.keychain or f"claude-sync-{a.name}"
    if a.auth == "bedrock":
        p["region"] = a.region
        p.update({"aws_profile": a.aws_profile} if a.aws_profile else {"aws_keys": f"claude-sync-{a.name}"} if a.aws_keys else {"keychain": a.keychain})

    created = not d.exists()
    before_reg = json.loads(json.dumps(reg))
    try:
        plugins_on, already = _profile_files(a, p, d, reg)
    except BaseException as exc:  # any failure: leave nothing half-made behind
        if created:
            shutil.rmtree(d, ignore_errors=True)
        save_registry(before_reg)
        try:
            write_launchers(before_reg)
        except Exception:
            pass
        print(f"Failed ({exc}). Rolled back; nothing was added.", file=sys.stderr)
        return 1
    return _profile_added(a, p, d, already, plugins_on)


def _profile_files(a, p, d, reg):
    """Create the config folder, share skills and folders, register and write the launcher."""
    d.mkdir(parents=True, exist_ok=True)
    s = load(OWNER / "settings.json")
    plugins_on = [n for n, on in s.pop("enabledPlugins", {}).items() if on]
    if a.auth != "bedrock" and isinstance(s.get("env"), dict):
        s["env"] = {k: v for k, v in s["env"].items() if not re.match(r"(ANTHROPIC_|AWS_|CLAUDE_CODE_USE_)", k)}
    (d / "settings.json").write_text(json.dumps(s, indent=2) + "\n")
    # skills: share the owner's (same as mirror)
    (d / "skills").mkdir(exist_ok=True)
    for sk in (OWNER / "skills").iterdir() if (OWNER / "skills").is_dir() else []:
        if not (d / "skills" / sk.name).exists():
            (d / "skills" / sk.name).symlink_to(sk.resolve())
    # folders already linked everywhere stay linked: point the new profile at them too
    already = [k for k in all_keys() if state(k) == "linked"]
    reg["profiles"].append(p)
    save_registry(reg)
    (d / "projects").mkdir(exist_ok=True)
    for k in already:
        (d / "projects" / k).symlink_to(OWNER / "projects" / k)
    write_launchers(reg)
    return plugins_on, already


def _profile_added(a, p, d, already, plugins_on):
    print(f"added {a.name}  ({a.auth}, {short(str(d))})")
    print(f"  settings copied from {owner_name()}" + ("" if a.auth == "bedrock" else " (Bedrock model and auth env removed)"))
    print(f"  {len(already)} linked folder(s) shared, skills linked, launcher `{a.name}` written to ~/.zshrc")
    print("\nNext:")
    print("  1. open a new terminal (or `source ~/.zshrc`)")
    if a.auth == "subscription":
        print(f"  2. run `{a.name}`, then `/login` and pick your Claude.ai account")
    elif p.get("aws_keys"):
        kid, sec = aws_key_svcs(p["aws_keys"])
        print("  2. store the AWS access key ID and secret (each prompts; nothing lands in shell history):")
        print(f"     {secret_add_hint(kid)}   <- the access key ID")
        print(f"     {secret_add_hint(sec)}   <- the secret access key")
        print(f"  3. run `{a.name}`")
    elif a.auth == "api-key" or p.get("keychain"):
        print(f"  2. store the {'API key' if a.auth == 'api-key' else 'Bedrock bearer token'} (it prompts; nothing lands in shell history):")
        print(f"     {secret_add_hint(p['keychain'])}")
        print(f"  3. run `{a.name}`")
    else:
        print(f"  2. make sure AWS profile `{a.aws_profile}` is logged in (aws sso login --profile {a.aws_profile}), then run `{a.name}`")
        if not a.region.startswith("us-"):
            print(f"     your model IDs use the `us.` prefix; for {a.region} change them in `/cs settings` (e.g. `eu.anthropic...`)")
    if plugins_on:
        print(f"  plugins aren't copied; install the ones you want:  CLAUDE_CONFIG_DIR={short(str(d))} claude plugin install <name>")
        print(f"     ({owner_name()} has: {', '.join(plugins_on)})")
    return 0



def aws_profiles():
    cfg = HOME / ".aws" / "config"
    if not cfg.is_file():
        return {}
    out, cur = {}, None
    for line in cfg.read_text().splitlines():
        if re.match(r"\s*\[", line):  # only [default] and [profile x]; skip [sso-session x], [services x]
            m = re.match(r"\s*\[(?:profile\s+(\S+)|(default))\s*\]", line)
            cur = (m.group(1) or m.group(2)) if m else None
            if cur:
                out[cur] = None
        elif cur and (r := re.match(r"\s*region\s*=\s*(\S+)", line)):
            out[cur] = r.group(1)
    return out


def profile_check(name=None):
    """Is each profile ready to launch? Checks files, launcher, Keychain item and AWS login; never prints secrets."""
    reg = registry()
    ok_all = True
    for p in reg["profiles"]:
        if name and p["name"] != name:
            continue
        d = Path(p["dir"]).expanduser()
        checks = [("config folder", d.is_dir()), ("settings.json is valid", isinstance(load(d / "settings.json"), dict) and (d / "settings.json").is_file())]
        if p.get("launcher") == "generated":
            checks.append((f"launcher `{p['name']}` in ~/.zshrc", ZSHRC.is_file() and f"{p['name']}() {{" in ZSHRC.read_text()))
        if p.get("keychain"):
            cmd = secret_get(p["keychain"]).split()
            found = bool(shutil.which(cmd[0])) and subprocess.run(cmd, capture_output=True).returncode == 0
            checks.append((f"{'Keychain' if MAC else 'Keyring'} item {p['keychain']}", found))
        if p.get("aws_keys"):
            for svc, what in zip(aws_key_svcs(p["aws_keys"]), ("access key ID", "secret access key")):
                checks.append((f"{'Keychain' if MAC else 'Keyring'} item {svc} ({what})", read_secret(svc) is not None))
        if p.get("aws_profile"):
            checks.append((f"AWS profile {p['aws_profile']} in ~/.aws/config", p["aws_profile"] in aws_profiles()))
            if shutil.which("aws"):
                r = subprocess.run(["aws", "sts", "get-caller-identity", "--profile", p["aws_profile"], "--query", "Account", "--output", "text"],
                                   capture_output=True, text=True, timeout=30)
                checks.append((f"AWS login works" + (f" (account {r.stdout.strip()})" if r.returncode == 0 else f": run `aws sso login --profile {p['aws_profile']}`"), r.returncode == 0))
        print(f"{p['name']}  ({p.get('auth', '?')}, {p['dir']})")
        for text, ok in checks:
            print(f"  {'✓' if ok else '✗'} {text}")
            ok_all &= ok
        if p.get("auth") == "subscription":
            print(f"  · sign-in happens inside Claude Code: run `{p['name']}`, then `/login` (once)")
    return 0 if ok_all else 1


def onboard(answers=None):
    """Interactive set-up for a new profile. Run it in a terminal: python3 <path to cs.py> onboard"""
    feed = iter(answers) if answers is not None else None

    def ask(q, default=None, choices=None):
        while True:
            prompt = f"{q}" + (f" [{default}]" if default else "") + ": "
            if feed is not None:
                v = next(feed, "")
                print(prompt + v)
            else:
                try:
                    v = input(prompt)
                except EOFError:
                    raise SystemExit("\ncancelled")
            v = v.strip() or (default or "")
            if not choices or v in choices:
                return v
            print(f"  pick one of: {', '.join(choices)}")

    reg = registry()
    taken = {p["name"] for p in reg["profiles"]}
    print("claude-sync · new profile\n")
    print("Current profiles: " + ", ".join(f"{p['name']} ({p.get('auth', '?')})" for p in reg["profiles"]) + "\n")
    print("What will this profile sign in with?")
    print("  1  Claude.ai account (Pro, Max, Team or Enterprise seat)")
    print("  2  Anthropic API key (Console, pay per token)")
    print("  3  Amazon Bedrock (an AWS account, like cc and cc-enterprise)")
    auth = {"1": "subscription", "2": "api-key", "3": "bedrock"}[ask("Choose 1, 2 or 3", "1", ["1", "2", "3"])]

    args = []
    if auth == "bedrock":
        profs = aws_profiles()
        print("\nHow does this Bedrock profile authenticate?")
        print("  1  an AWS CLI profile (SSO or keys in ~/.aws), like cc")
        print("  2  a Bedrock API key (bearer token) kept in Keychain, like cc-enterprise")
        print("  3  an AWS access key ID + secret, kept in " + ("Keychain" if MAC else "the system keyring"))
        how = ask("Choose 1, 2 or 3", "1", ["1", "2", "3"])
        if how == "1":
            listed = list(profs)
            if listed:
                print("\nAWS profiles in ~/.aws/config:")
                for i, n in enumerate(listed, 1):
                    print(f"  {i:>2}  {n}" + (f"  ({profs[n]})" if profs[n] else ""))
            pick = ask("AWS profile (number or name)", listed[0] if listed else None)
            aws = listed[int(pick) - 1] if pick.isdigit() and 0 < int(pick) <= len(listed) else pick
            if not aws:
                raise SystemExit("an AWS profile is required")
            args += ["--aws-profile", aws]
            suggested = "cc-" + re.sub(r"^risk-", "", aws).lower()
            region_default = profs.get(aws) or "us-east-1"
        else:
            suggested, region_default = "cc-bedrock", "us-east-1"
        region = ask("AWS region", region_default)
        args += ["--region", region]
    else:
        suggested = {"subscription": "cc-max", "api-key": "cc-api"}[auth]
    while suggested in taken:
        suggested += "2"
    name = ask("\nName (it becomes the command you type)", suggested)
    if auth == "bedrock" and "--aws-profile" not in args:
        args += ["--aws-keys"] if how == "3" else ["--keychain", f"claude-sync-{name}"]

    preview = {"name": name, "dir": f"~/.claude-{re.sub(r'^cc-', '', name)}", "auth": auth}
    if auth == "api-key":
        preview["keychain"] = f"claude-sync-{name}"
    if auth == "bedrock":
        preview["region"] = args[args.index("--region") + 1]
        if "--aws-profile" in args:
            preview["aws_profile"] = args[args.index("--aws-profile") + 1]
        elif "--aws-keys" in args:
            preview["aws_keys"] = f"claude-sync-{name}"
        else:
            preview["keychain"] = args[args.index("--keychain") + 1]
    problems = preflight(auth, preview.get("keychain") or preview.get("aws_keys"), preview.get("aws_profile"))
    if problems:
        print("\nCan't set this profile up yet. Nothing was changed. Fix this first:")
        for m in problems:
            print(f"  - {m}")
        return 1
    print(f"\nThis adds `{name}` with config in {preview['dir']}, settings copied from {owner_name()},")
    print("your linked folders and skills shared, and this launcher in ~/.zshrc:\n")
    print("  " + launcher(preview).replace("\n", "\n  ") + "\n")
    if ask("Create it? (y/n)", "y", ["y", "n", "Y", "N"]).lower() != "y":
        print("nothing changed")
        return 0
    if profile_add([name, "--auth", auth] + args, registry()) != 0:
        return 1

    wanted = [(svc, what) for svc, what in (
        [(preview["keychain"], "API key" if auth == "api-key" else "Bedrock API key")] if preview.get("keychain") else
        list(zip(aws_key_svcs(preview["aws_keys"]), ("AWS access key ID", "AWS secret access key"))) if preview.get("aws_keys") else [])]
    store = "Keychain" if MAC else "the system keyring"
    for svc, what in wanted:
        if ask(f"\nStore the {what} in {store} now? It prompts twice, input hidden (y/n)", "y", ["y", "n", "Y", "N"]).lower() == "y":
            if feed is not None:
                print("  (skipped in this run)")
            elif not MAC and not shutil.which("secret-tool"):
                print("  `secret-tool` (libsecret-tools) isn't installed; install it, then run the command above")
            else:
                print("  stored" if store_secret(svc) else f"  not stored; run later: {secret_add_hint(svc)}")
    reg_entry = next((p for p in registry()["profiles"] if p["name"] == name), {})
    bed = (reg_entry["region"], reg_entry.get("aws_profile"), reg_entry.get("aws_keys")) if reg_entry.get("auth") == "bedrock" else None
    security_step(name, Path(reg_entry["dir"]).expanduser(), ask, bed)
    print("\nChecking the new profile:")
    profile_check(name)
    print(f"\nOpen a new terminal (or `source ~/.zshrc`) and run `{name}`.")
    return 0


SAFE_ARG = re.compile(r"[A-Za-z0-9_.@:/+-]+")


def can_resume(k):
    """Profiles that see the owner's bucket for k: the owner and every linked profile."""
    ls = link_states(k)
    return [owner_name()] + [n for n in names() if ls.get(n) == "linked"]


def backup_settings(name, f):
    """Copy a profile's settings.json aside before changing it; keep the newest 10 per profile."""
    if not f.is_file():
        return None
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{time.time_ns() % 1_000_000:06d}"
    dest = BACKUPS / f"settings-{name}-{stamp}.json"
    shutil.copy2(f, dest)
    mine = re.compile(re.escape(f"settings-{name}-") + r"\d{8}-\d{6}(?:-\d{6})?\.json")  # exact name: cc never prunes cc-enterprise
    for old in sorted(p for p in BACKUPS.iterdir() if mine.fullmatch(p.name))[:-10]:
        old.unlink()
    return dest


def write_json_atomic(f, data):
    target = f.resolve() if f.is_symlink() else f  # keep a symlinked settings.json a symlink
    text = data if isinstance(data, str) else json.dumps(data, indent=2) + "\n"
    tmp = target.with_name(f".{target.name}.cs-tmp")
    tmp.write_text(text if text.endswith("\n") else text + "\n")
    if target.is_file():
        os.chmod(tmp, target.stat().st_mode & 0o777)
    os.replace(tmp, target)



# ---------------------------------------------------------------- security

# Claude Code has no .claudeignore file; the mechanism is permissions.deny in settings.json.
# These stop Claude's own Read tool. A shell command (`cat .env`) is a separate permission, so this is a
# guardrail, not a sandbox.
DENY_RULES = ["Read(./.env)", "Read(./.env.*)", "Read(**/*.pem)", "Read(**/*.key)",
              "Read(./secrets/**)", "Read(~/.aws/**)", "Read(~/.ssh/**)"]


def deny_missing(settings):
    perms = settings.get("permissions")
    have = perms.get("deny", []) if isinstance(perms, dict) else []
    return [r for r in DENY_RULES if r not in have] if isinstance(have, list) else list(DENY_RULES)


def add_deny_rules(name, f):
    """Add the missing deny rules to one settings.json (backed up first). Returns how many were added."""
    try:
        s = json.loads(f.read_text()) if f.is_file() else {}
    except (OSError, ValueError):
        return 0
    perms = s.setdefault("permissions", {})
    if not isinstance(perms, dict) or not isinstance(perms.setdefault("deny", []), list):
        return 0
    missing = deny_missing(s)
    if missing:
        backup_settings(name, f)
        perms["deny"].extend(missing)
        write_json_atomic(f, s)
    return len(missing)


def bedrock_logging(region, aws_profile=None, aws_keys=None):
    """('on'|'off'|'unknown', detail). Asks AWS whether model invocation logging is configured in this region."""
    if not shutil.which("aws"):
        return "unknown", "the AWS CLI isn't installed"
    cmd = ["aws", "bedrock", "get-model-invocation-logging-configuration", "--region", region, "--output", "json"]
    if aws_profile:
        cmd += ["--profile", aws_profile]
    env = None
    if aws_keys:  # access-key profile: hand the stored keys to this one AWS call only
        kid, sec = (read_secret(x) for x in aws_key_svcs(aws_keys))
        if not (kid and sec):
            return "unknown", "the access key isn't stored yet"
        env = {**os.environ, "AWS_ACCESS_KEY_ID": kid, "AWS_SECRET_ACCESS_KEY": sec}
        for v in ("AWS_PROFILE", "AWS_SESSION_TOKEN"):
            env.pop(v, None)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "unknown", str(exc)[:100]
    if r.returncode != 0:
        lines = r.stderr.strip().splitlines()
        return "unknown", (lines[-1] if lines else "the AWS call failed")[:140]
    try:
        cfg = json.loads(r.stdout or "{}").get("loggingConfig")
    except ValueError:
        return "unknown", "unreadable answer from AWS"
    if not cfg:
        return "off", ""
    return "on", ", ".join(k.replace("Config", "") for k in ("s3Config", "cloudWatchConfig") if cfg.get(k))


def explain_logging(state, detail, region):
    if state == "off":
        print(f"  \u26a0  Bedrock invocation logging is OFF in {region}. Nothing records which prompts and files were sent to the model,")
        print("     so if something sensitive is exposed you can't tell what or when. CloudTrail logs the API calls but not their content.")
        print("     Turn it on in the Bedrock console (Settings > Model invocation logging), sending to an encrypted, private S3 bucket or")
        print("     CloudWatch log group. The logs contain full prompts and replies, so restrict who can read them.")
    elif state == "on":
        print(f"  \u2713  Bedrock invocation logging is on in {region} ({detail}). The logs hold full prompts and replies: keep that destination private and encrypted.")
    else:
        print(f"  ?  Couldn't check Bedrock invocation logging in {region}: {detail}.")
        print("     Check it yourself: `aws bedrock get-model-invocation-logging-configuration --region " + region + "`")


def profile_bedrock(name, d, settings):
    """(region, aws_profile) when this profile talks to Bedrock, else None."""
    reg = next((p for p in registry()["profiles"] if p["name"] == name), {})
    env = settings.get("env") if isinstance(settings.get("env"), dict) else {}
    if reg.get("auth") != "bedrock" and str(env.get("CLAUDE_CODE_USE_BEDROCK", "")).lower() not in ("1", "true"):
        return None
    region = reg.get("region") or env.get("AWS_REGION") or env.get("AWS_DEFAULT_REGION") or os.environ.get("AWS_REGION") or "us-east-1"
    return region, reg.get("aws_profile") or env.get("AWS_PROFILE"), reg.get("aws_keys")


def hook_on(settings):
    ends = settings.get("hooks", {}).get("SessionEnd", []) if isinstance(settings.get("hooks"), dict) else []
    return any(HOOK_CMD == h.get("command") for e in ends for h in e.get("hooks", []))


def security_cmd(args):
    """Audit every profile: secret-read rules, auto-redact hook, Bedrock invocation logging. --apply fixes the first two."""
    apply = "--apply" in args
    todo = 0
    for n, d in profiles():
        f = d / "settings.json"
        try:
            s = json.loads(f.read_text()) if f.is_file() else {}
        except (OSError, ValueError):
            print(f"{label(n)}: skipped, {short(f)} isn't valid JSON (fix it with /cs settings)\n")
            continue
        print(f"{label(n)}  ({short(str(d))})")
        miss = deny_missing(s)
        if miss and apply:
            print(f"  \u2713  added {add_deny_rules(n, f)} secret-read rule(s) to permissions.deny")
        elif miss:
            todo += 1
            print(f"  \u2717  Claude may read secrets: {len(miss)} of {len(DENY_RULES)} deny rules missing ({', '.join(miss[:3])}{', ...' if len(miss) > 3 else ''})")
        else:
            print("  \u2713  secret-read rules in place")
        if hook_on(s):
            print("  \u2713  auto-redact hook on (credentials are scrubbed from each transcript when a session ends)")
        elif apply:
            hooks_cmd(["install"])
            print("  \u2713  auto-redact hook installed (all profiles)")
        else:
            todo += 1
            print("  \u2717  auto-redact hook off: keys you paste into a chat stay in the transcript")
        bed = profile_bedrock(n, d, s)
        if bed:
            explain_logging(*bedrock_logging(*bed), bed[0])
        if s.get("cleanupPeriodDays") is None:
            print("  \u00b7  transcripts are kept for the default period; set `cleanupPeriodDays` in /cs settings to keep less history on disk")
        print()
    if todo and not apply:
        print(f"{todo} thing(s) to fix. Run `cs.py security --apply` to add the deny rules and the hook (settings are backed up first).")
    print("Also run `/cs scan` to find credentials already sitting in old transcripts. Rotating a leaked key is the real fix.")
    return 0


def security_step(name, d, ask, bed):
    """Onboarding: offer the guardrails for the profile that was just created."""
    print("\nSecurity check")
    f = d / "settings.json"
    try:
        s = json.loads(f.read_text()) if f.is_file() else {}
    except (OSError, ValueError):
        s = {}
    if deny_missing(s):
        print("  Claude can read any file you can, including .env files, private keys, ~/.aws and ~/.ssh.")
        if ask("  Block those with deny rules in this profile (recommended) (y/n)", "y", ["y", "n", "Y", "N"]).lower() == "y":
            print(f"  \u2713  added {add_deny_rules(name, f)} deny rule(s). (This stops Claude's Read tool; it is a guardrail, not a sandbox.)")
    else:
        print("  \u2713  secret-read rules already in place")
    if not hook_on(s):
        print("  Keys pasted into a chat are saved in the transcript on disk.")
        if ask("  Scrub credentials from each session automatically when it ends (recommended) (y/n)", "y", ["y", "n", "Y", "N"]).lower() == "y":
            hooks_cmd(["install"])
    else:
        print("  \u2713  auto-redact hook on")
    if bed:
        print()
        explain_logging(*bedrock_logging(*bed), bed[0])


def migrate_legacy():
    """One-time move of the old scattered files into ~/.config/claude-sync. Never overwrites anything."""
    moves = [(HOME / ".claude-sync" / "profiles.json", REGISTRY),
             (HOME / ".claude-sync-backups", BACKUPS),
             (HOME / ".claude-sync-archive", ARCHIVE),
             (HOME / ".claude-sync-cache" / "usage.json", USAGE_CACHE)]
    for old, new in moves:
        if old.exists() and not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(new))
    for rc in (".zshrc", ".bashrc"):  # old rc backups sat in the home folder
        for old in HOME.glob(f"{rc}.bak-cs-2*"):
            BACKUPS.mkdir(parents=True, exist_ok=True)
            dest = BACKUPS / f"{rc}-{old.name.rsplit('-cs-', 1)[1]}"
            if not dest.exists():
                shutil.move(str(old), str(dest))
    for d in (HOME / ".claude-sync", HOME / ".claude-sync-cache"):
        try:
            d.rmdir()  # only if now empty
        except OSError:
            pass


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    arg = argv[2] if len(argv) > 2 else None
    if cmd in ("help", "-h", "--help"):
        print(Path(__file__).with_name("HELP.md").read_text())
        return 0
    try:
        migrate_legacy()
    except OSError as exc:  # never block a command because an old file couldn't move
        print(f"claude-sync: couldn't move old files into {CONFIG} ({exc})", file=sys.stderr)
    if cmd == "resume":
        return resume(arg, argv[3] if len(argv) > 3 else None)
    if cmd == "profile":
        return profile_cmd(argv[2:])
    if cmd == "onboard":
        return onboard()
    if cmd == "redact-hook":
        return redact_hook()
    if cmd == "security":
        return security_cmd(argv[2:])
    if cmd == "hooks":
        return hooks_cmd(argv[2:])
    if cmd == "scan":
        return scan(everything=arg == "--all")
    if cmd in ("tidy", "mirror", "redact"):
        return {"tidy": tidy, "mirror": mirror, "redact": redact}[cmd](apply=arg == "--apply")
    if cmd == "spend":
        return spend()
    if cmd == "settings":
        return settings_server(open_browser=arg != "--no-open")
    if cmd == "enable" and arg == "--all":
        return enable_all()
    folder = os.path.realpath(arg or os.getcwd())
    fns = {"enable": enable, "disable": disable, "badge": badge,
           "status": lambda _: status(), "browser": lambda _: browser(), "scan": lambda _: scan()}
    if cmd not in fns:
        print(__doc__ + "\nFull cheat sheet: cs.py help", file=sys.stderr)
        return 1
    return fns[cmd](folder)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
