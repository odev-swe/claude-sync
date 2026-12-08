"""Self-check for cs.py against a throwaway HOME. Run: python3 test_cs.py"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

CS = Path(__file__).with_name("cs.py")


os.environ.pop("XDG_CONFIG_HOME", None)  # the suite must never touch the real config folder
STUBS = tempfile.mkdtemp()  # fake claude / secret-tool / aws so the preflight passes on any machine
for _n in ("claude", "secret-tool", "security", "aws"):
    Path(STUBS, _n).write_text("#!/bin/sh\nexit 1\n")
    os.chmod(Path(STUBS, _n), 0o755)
os.environ["PATH"] = STUBS + os.pathsep + os.environ["PATH"]


def run(home, *args, env=None):
    e = {**os.environ, "HOME": str(home), **(env or {})}
    return subprocess.run([sys.executable, CS, *args], env=e, capture_output=True, text=True)


with tempfile.TemporaryDirectory() as h:
    home = Path(h).resolve()
    folder = home / "work" / "repo.x"
    folder.mkdir(parents=True, exist_ok=True)
    k = re.sub(r"[^a-zA-Z0-9]", "-", str(folder))
    # the default registry is a single profile; this suite also exercises a second one
    (home / ".config/claude-sync").mkdir(parents=True, exist_ok=True)
    (home / ".config/claude-sync/profiles.json").write_text(json.dumps({"profiles": [
        {"name": "cc", "dir": "~/.claude", "auth": "bedrock", "launcher": "manual"},
        {"name": "cc-enterprise", "dir": "~/.claude-enterprise", "auth": "bedrock", "launcher": "manual"}]}))
    o, e = home / ".claude/projects" / k, home / ".claude-enterprise/projects" / k
    for b, sid in ((o, "a"), (e, "b")):
        (b / "memory").mkdir(parents=True, exist_ok=True)
        (b / f"{sid}.jsonl").write_text(f'{{"cwd":"{folder}"}}\n')
        (b / "memory" / "MEMORY.md").write_text(f"- from {sid}\n")
    (e / "b" / "subagents").mkdir(parents=True, exist_ok=True)
    # session copied across, then continued on the enterprise side: longer copy must win
    (o / "c.jsonl").write_text("1\n")
    (e / "c.jsonl").write_text("1\n2\n")

    # split folder shows in badge and status
    assert "split (2 sessions in enterprise)" in run(home, "badge", folder).stdout
    assert "✂  split" in run(home, "status").stdout

    # differing memory blocks enable, nothing moved
    r = run(home, "enable", folder)
    assert r.returncode == 2 and "CONFLICTS" in r.stdout and "c.jsonl" not in r.stdout, r
    assert not e.is_symlink() and (e / "b.jsonl").exists()

    # once identical, enable merges both sides into the owner and links
    (e / "memory" / "MEMORY.md").write_text("- from a\n")
    r = run(home, "enable", folder)
    assert r.returncode == 0, r
    assert e.is_symlink() and e.resolve() == o.resolve()
    assert {p.name for p in o.iterdir()} == {"a.jsonl", "b.jsonl", "c.jsonl", "b", "memory"}
    assert (o / "c.jsonl").read_text() == "1\n2\n"
    assert len(list((home / ".config/claude-sync/backups").glob("*.tgz"))) == 1
    assert "linked" in run(home, "badge", folder, env={"CLAUDE_CONFIG_DIR": str(home / ".claude-enterprise")}).stdout
    assert run(home, "enable", folder).stdout.startswith("already linked")

    # backups: keep the newest KEEP_BACKUPS for this folder, never touch a longer key's backups
    bk = home / ".config/claude-sync/backups"
    for i in range(7):
        (bk / f"{k}-2020010{i}-000000.tgz").write_text("x")
    (bk / f"{k}-tofu-20200101-000000.tgz").write_text("x")
    run(home, "disable", folder); assert run(home, "enable", folder).returncode == 0
    assert len([p for p in bk.iterdir() if re.fullmatch(re.escape(k) + r"-\d{8}-\d{6}\.tgz", p.name)]) == 5
    assert (bk / f"{k}-tofu-20200101-000000.tgz").exists()

    # resume: prefix finds the session; linked prefers the caller's profile; stdout is only the command
    (o / "abcd1234-0000.jsonl").write_text(f'{{"cwd":"{folder}"}}\n')
    r = run(home, "resume", "abcd")
    assert r.returncode == 0 and r.stdout.strip() == f"cd {folder} && cc --resume abcd1234-0000", r
    r = run(home, "resume", "abcd", env={"CLAUDE_CONFIG_DIR": str(home / ".claude-enterprise")})
    assert r.stdout.strip().endswith("cc-enterprise --resume abcd1234-0000"), r
    assert run(home, "resume", "ab").returncode == 1 and run(home, "resume", "ffff").returncode == 1

    # disable gives each profile its own full copy again
    assert run(home, "disable", folder).returncode == 0
    assert not e.is_symlink() and (e / "a.jsonl").exists() and (o / "b.jsonl").exists()

    # enable --all links clean split folders and reports the ones needing a merge
    def bucket(name, mem_cc, mem_ent):
        f = home / "work" / name; f.mkdir()
        kk = re.sub(r"[^a-zA-Z0-9]", "-", str(f))
        for b, sid, m in ((home / ".claude/projects" / kk, "x1111111", mem_cc), (home / ".claude-enterprise/projects" / kk, "y2222222", mem_ent)):
            (b / "memory").mkdir(parents=True, exist_ok=True)
            (b / f"{sid}.jsonl").write_text(f'{{"cwd":"{f}"}}\n')
            (b / "memory" / "MEMORY.md").write_text(m)
        return home / ".claude-enterprise/projects" / kk
    clean, messy = bucket("clean", "same", "same"), bucket("messy", "a", "b")
    r = run(home, "enable", "--all")
    assert r.returncode == 2 and clean.is_symlink() and not messy.is_symlink() and "messy" in r.stdout, r

    # status warns when the profiles' cleanup periods differ
    assert "cleanupPeriodDays differs" not in run(home, "status").stdout
    (home / ".claude-enterprise/settings.json").write_text('{"cleanupPeriodDays": 7}')
    assert "cc 30, enterprise 7" in run(home, "status").stdout

    # scan reports kind and line, never the value
    fake = "AKIA" + "QQQQQQQQQQQQQQQQ"
    (o / "leaky9999.jsonl").write_text(f'{{"cwd":"{folder}"}}\n{{"message":"key {fake}"}}\n{{"x":"password\\":\\"hunter22hunter"}}\n')
    r = run(home, "scan")
    assert "AWS access key id: 1 line(s), e.g. 2" in r.stdout and "password/token assignment: 1 line(s), e.g. 3" in r.stdout, r
    assert fake not in r.stdout and "hunter22" not in r.stdout

    # session time comes from the last message, not the file's mtime
    import cs
    old = home / "old.jsonl"
    old.write_text('{"timestamp":"2020-01-02T03:04:05.000Z"}\n')
    assert cs.active(old) == 1577934245.0

    # ---- spend: prices normalise Bedrock ids; usage dedupes repeated lines; profile comes from session-env
    assert cs.price_for("us.anthropic.claude-opus-5-5") == cs.PRICES["claude-opus-5-5"]
    assert cs.price_for("anthropic.claude-haiku-4-5-20251001-v1:0") == cs.PRICES["claude-haiku-4-5"]
    assert cs.cost("claude-opus-5-5", [1e6, 1e6, 1e6, 1e6]) == 4 + 20 + 5 + 0.20
    msg = lambda mid, ts="2020-01-02T03:04:05Z": json.dumps({"type": "assistant", "timestamp": ts, "message": {"id": mid, "model": "claude-opus-5-5", "usage": {"input_tokens": 1000000, "output_tokens": 0}}})
    spent = o / "spend1111.jsonl"
    spent.write_text("\n".join([msg("m1"), msg("m1"), msg("m2"), json.dumps({"type": "assistant", "timestamp": "2020-01-02T03:04:05Z", "message": {"id": "s", "model": "<synthetic>", "usage": {"input_tokens": 9}}})]) + "\n")
    assert cs.session_usage(spent) == {"2020-W01": {"claude-opus-5-5": [2000000, 0, 0, 0]}}
    (home / ".claude-enterprise/session-env/spend1111").mkdir(parents=True, exist_ok=True)
    r = run(home, "spend")
    assert r.returncode == 0 and "2020-W01" in r.stdout and "$8.00" in r.stdout, r
    assert r.stdout.split("2020-W01")[1].split()[:2] == ["–", "$8.00"], r.stdout  # cc –, enterprise $8.00
    assert "Not priced" not in r.stdout

    # ---- tidy: only empty, idle sessions; --apply archives them
    old = "2020-01-01T00:00:00Z"
    empty = o / "empty111.jsonl"
    empty.write_text(json.dumps({"type": "user", "timestamp": old, "message": {"content": "<command-name>/clear</command-name>"}}) + "\n" + json.dumps({"type": "assistant", "timestamp": old, "message": {"content": []}}) + "\n")
    real = o / "real1111.jsonl"
    real.write_text(json.dumps({"type": "user", "timestamp": old, "message": {"content": "fix the build"}}) + "\n")
    r = run(home, "tidy")
    assert "empty111" in r.stdout and "real1111" not in r.stdout and empty.exists(), r
    assert run(home, "tidy", "--apply").returncode == 0 and not empty.exists() and real.exists()
    assert list((home / ".config/claude-sync/archive").rglob("empty111.jsonl"))

    # ---- mirror: one-sided skills get linked into the other profile; same-name copies are left alone
    for d, n in ((".claude", "onlycc"), (".claude-enterprise", "onlyent"), (".claude", "both"), (".claude-enterprise", "both")):
        (home / d / "skills" / n).mkdir(parents=True, exist_ok=True)
    r = run(home, "mirror")
    assert "would link  onlycc  into enterprise" in r.stdout and "differs      both" in r.stdout, r
    run(home, "mirror", "--apply")
    assert (home / ".claude-enterprise/skills/onlycc").resolve() == (home / ".claude/skills/onlycc").resolve()
    assert (home / ".claude/skills/onlyent").is_symlink() and not (home / ".claude/skills/both").is_symlink()

    # ---- redact: dry run changes nothing; apply rewrites and keeps valid JSON; files in use are skipped
    leak = o / "leak2222.jsonl"
    leak.write_text(json.dumps({"message": f"key {fake} end"}) + "\n")
    os.utime(leak, (1, 1))
    busy = o / "busy3333.jsonl"
    busy.write_text(json.dumps({"message": f"key {fake}"}) + "\n")
    r = run(home, "redact")
    assert "would redact" in r.stdout and fake in leak.read_text() and fake not in r.stdout, r
    run(home, "redact", "--apply")
    line = leak.read_text().strip()
    assert fake not in line and json.loads(line)["message"] == "key [redacted] end"
    assert fake in busy.read_text()

    # ---- auto-redact hook: only the ended session's transcript inside a profile; install is idempotent
    ended = o / "endd1111.jsonl"
    ended.write_text(json.dumps({"message": f"key {fake}"}) + "\n")
    outside = home / "notes.jsonl"
    outside.write_text(json.dumps({"message": f"key {fake}"}) + "\n")
    hook = lambda path: subprocess.run([sys.executable, CS, "redact-hook"], input=json.dumps({"transcript_path": str(path)}),
                                       text=True, capture_output=True, env={**os.environ, "HOME": str(home)})
    assert hook(ended).returncode == 0 and fake not in ended.read_text() and "[redacted]" in ended.read_text()
    assert hook(outside).returncode == 0 and fake in outside.read_text()
    assert subprocess.run([sys.executable, CS, "redact-hook"], input="not json", text=True, env={**os.environ, "HOME": str(home)}).returncode == 0
    assert "auto-redact on  (changed)" in run(home, "hooks", "install").stdout
    assert "(changed)" not in run(home, "hooks", "install").stdout
    hooks = json.loads((home / ".claude/settings.json").read_text())["hooks"]["SessionEnd"]
    assert sum(h["command"] == cs.HOOK_CMD for e in hooks for h in e["hooks"]) == 1
    # a hook left by an older install / moved folder is reported as stale and replaced, never duplicated
    sj = home / ".claude/settings.json"
    d = json.loads(sj.read_text())
    d["hooks"]["SessionEnd"][0]["hooks"][0]["command"] = "python3 ~/.claude/skills/cs/cs.py redact-hook"
    sj.write_text(json.dumps(d))
    assert "STALE" in run(home, "hooks", "status").stdout
    assert "(changed)" in run(home, "hooks", "install").stdout
    hooks = json.loads(sj.read_text())["hooks"]["SessionEnd"]
    assert [h["command"] for e in hooks for h in e["hooks"]] == [cs.HOOK_CMD]
    assert "STALE" not in run(home, "hooks", "status").stdout
    run(home, "hooks", "remove")
    assert "SessionEnd" not in json.loads((home / ".claude/settings.json").read_text()).get("hooks", {})

    # ---- settings editor: secret URL, Host/Origin/token checks, validation, backup, atomic save, Done stops it
    import urllib.request, urllib.error
    (home / ".claude/settings.json").write_text('{"model": "opus"}\n')
    srv = subprocess.Popen([sys.executable, CS, "settings", "--no-open"], env={**os.environ, "HOME": str(home)}, stdout=subprocess.PIPE, text=True)
    url = srv.stdout.readline().split()[-1]
    origin = url.rsplit("/", 1)[0]
    def call(path, body=None, headers=None):
        req = urllib.request.Request(origin + path, data=None if body is None else json.dumps(body).encode(), headers=headers or {}, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode()
    ok_h = {"Origin": origin, "X-CS-Token": url.rsplit("/", 1)[1], "Content-Type": "application/json"}
    assert call("/" + url.rsplit("/", 1)[1])[0] == 200 and call("/")[0] == 404
    assert call("/" + url.rsplit("/", 1)[1], headers={"Host": "evil.example"})[0] == 404
    assert call("/save", {"profile": "cc", "text": "{}"}, {**ok_h, "X-CS-Token": "wrong"})[0] == 403
    assert call("/save", {"profile": "cc", "text": "{}"}, {**ok_h, "Origin": "http://evil.example"})[0] == 403
    assert call("/save", {"profile": "cc", "text": "{nope"}, ok_h)[0] == 400
    assert call("/save", {"profile": "cc", "text": "[1]"}, ok_h)[0] == 400
    code, out = call("/save", {"profile": "cc", "text": '{"model": "sonnet"}'}, ok_h)
    assert code == 200 and json.loads((home / ".claude/settings.json").read_text()) == {"model": "sonnet"}, out
    assert list((home / ".config/claude-sync/backups").glob("settings-cc-*.json"))
    assert call("/done", {}, ok_h)[0] == 200 and srv.wait(timeout=10) == 0

    # ---- profiles: add one of each kind, launchers parse, linked folders and skills follow, N-way enable
    assert run(home, "profile", "add", "cc-max", "--auth", "subscription").returncode == 0
    reg = json.loads((home / ".config/claude-sync/profiles.json").read_text())
    assert [p["name"] for p in reg["profiles"]] == ["cc", "cc-enterprise", "cc-max"]
    mx = home / ".claude-max"
    assert "ANTHROPIC_DEFAULT_OPUS_MODEL" not in (mx / "settings.json").read_text()
    assert (mx / "projects" / k).resolve() == o.resolve() and (mx / "skills" / "onlycc").exists()
    assert run(home, "profile", "add", "cc-api", "--auth", "api-key").returncode == 0
    assert run(home, "profile", "add", "cc-eu", "--auth", "bedrock", "--region", "eu-west-1", "--aws-profile", "p2").returncode == 0
    assert run(home, "profile", "add", "cc-bad", "--auth", "bedrock").returncode == 1          # no region
    assert run(home, "profile", "add", "cc-max", "--auth", "subscription").returncode == 1     # exists
    rc = (home / ".zshrc").read_text()
    assert "cc-max() {" in rc and "-u ANTHROPIC_API_KEY" in rc and "claude-sync-cc-api" in rc and ("security find-generic-password" in rc or "secret-tool lookup" in rc)
    assert 'AWS_PROFILE="p2"' in rc and 'AWS_REGION="eu-west-1"' in rc and "sk-" not in rc
    assert subprocess.run(["zsh", "-n", str(home / ".zshrc")]).returncode == 0
    # a folder with sessions in three profiles links everywhere in one go
    tri = home / "work" / "tri"; tri.mkdir()
    tk = re.sub(r"[^a-zA-Z0-9]", "-", str(tri))
    for d, sid in ((".claude", "dd111111"), (".claude-enterprise", "dd222222"), (".claude-max", "dd333333")):
        (home / d / "projects" / tk).mkdir(parents=True, exist_ok=True)
        (home / d / "projects" / tk / f"{sid}.jsonl").write_text(f'{{"cwd":"{tri}"}}\n')
    assert "max 1" in run(home, "status").stdout
    assert run(home, "enable", tri).returncode == 0
    tb = home / ".claude/projects" / tk
    assert {p.name for p in tb.iterdir()} == {"dd111111.jsonl", "dd222222.jsonl", "dd333333.jsonl"}
    for d in (".claude-enterprise", ".claude-max", ".claude-api", ".claude-eu"):
        assert (home / d / "projects" / tk).resolve() == tb.resolve(), d
    assert run(home, "badge", tri, env={"CLAUDE_CONFIG_DIR": str(mx)}).stdout.strip() == "🏢 max · 🔗 linked"
    assert run(home, "resume", "dd33", "max").stdout.strip().endswith("cc-max --resume dd333333")
    env5 = {"CS_NO_OPEN": "1", "TMPDIR": str(home)}
    assert run(home, "browser", env=env5).returncode == 0
    page = (home / "claude-sync.html").read_text()
    assert page.count("<option value=\"cc") >= 5 and "<select class=prof" in page and "class=frow" in page
    (home / ".aws").mkdir(exist_ok=True)
    (home / ".aws/config").write_text("[default]\nregion = us-west-2\n[sso-session odev]\nsso_region = us-east-1\n[profile risk-x]\nregion = eu-west-1\n")
    r = subprocess.run([sys.executable, "-c", "import cs; print(sorted(cs.aws_profiles().items()))"], cwd=CS.parent, capture_output=True, text=True, env={**os.environ, "HOME": str(home)})
    assert r.stdout.strip() == "[('default', 'us-west-2'), ('risk-x', 'eu-west-1')]", r

    # onboarding wizard: answers on stdin; secrets never asked for here (Keychain step declined)
    def wizard(answers):
        return subprocess.run([sys.executable, CS, "onboard"], input="\n".join(answers) + "\n", text=True, capture_output=True,
                              env={**os.environ, "HOME": str(home)})
    r = wizard(["1", "", "y", "n", "n"])                       # Claude.ai login, default name (cc-max is taken -> cc-max2)
    assert r.returncode == 0 and "added cc-max2" in r.stdout and "cc-max2() {" in r.stdout, r.stdout[-800:]
    r = wizard(["2", "cc-console", "y", "n", "y", "n"])         # API key, own name, skip storing the key
    assert r.returncode == 0 and "item claude-sync-cc-console" in r.stdout, r.stdout[-800:]
    assert "nothing changed" in wizard(["1", "cc-nope", "n"]).stdout and not (home / ".claude-nope").exists()
    assert subprocess.run(["zsh", "-n", str(home / ".zshrc")]).returncode == 0
    assert "✓ config folder" in run(home, "profile", "check", "cc-max2").stdout
    assert "Security check" in r.stdout and "added 7 deny rule(s)" in r.stdout, r.stdout[-600:]
    cons = json.loads((home / ".claude-console/settings.json").read_text())
    assert set(cons["permissions"]["deny"]) >= {"Read(./.env)", "Read(~/.ssh/**)"}
    # audit: unprotected profiles are flagged, --apply fixes them, and a second run is clean
    r = run(home, "security")
    assert r.returncode == 0 and "deny rules missing" in r.stdout and "auto-redact hook off" in r.stdout, r.stdout
    r = run(home, "security", "--apply")
    assert r.returncode == 0 and "added" in r.stdout and "hook installed" in r.stdout, r.stdout
    r = run(home, "security")
    assert "missing" not in r.stdout and "hook off" not in r.stdout and "thing(s) to fix" not in r.stdout, r.stdout
    sj = json.loads((home / ".claude/settings.json").read_text())
    assert sj["permissions"]["deny"].count("Read(./.env)") == 1   # never duplicated
    assert run(home, "profile", "remove", "cc-eu").returncode == 0 and "cc-eu()" not in (home / ".zshrc").read_text()
    assert run(home, "profile", "remove", "cc").returncode == 1   # the owner stays

    # preflight: a missing tool stops everything before a single file is written
    nopath = {"PATH": "/usr/bin:/bin"}
    before = sorted(p.name for p in home.iterdir())
    bare = Path(tempfile.mkdtemp())  # a PATH with no claude, no secret tool, no aws
    r = run(home, "profile", "add", "cc-nokey", "--auth", "api-key", env={"PATH": str(bare)})
    assert r.returncode == 1 and "Nothing was changed" in r.stderr and "isn't installed" in r.stderr and "isn't on your PATH" in r.stderr, r
    assert sorted(p.name for p in home.iterdir()) == before and not (home / ".claude-nokey").exists()
    assert "cc-nokey" not in (home / ".config/claude-sync/profiles.json").read_text()
    assert "cc-nokey" not in (home / ".zshrc").read_text()

    # secrets never reach the browser page
    sys.path.insert(0, str(CS.parent))
    from cs import mask
    m = mask({"env": {"X": "1"}, "apiKeyHelper": "s", "model": "opus", "mcp": {"headers": {"A": "t"}}})
    assert m == {"env": {"X": "••••"}, "apiKeyHelper": "••••", "model": "opus", "mcp": {"headers": {"A": "••••"}}}

    # credential shapes pasted into prompts never reach the page
    from cs import scrub
    fake = "AKIA" + "ABCDEFGHIJKLMNOP"
    assert "[hidden]" in scrub(f"export AWS_ACCESS_KEY_ID={fake}") and fake not in scrub(f"key {fake} here")
    sk = "wJalrXUtnFEMI/K7MDENG/bPxRfiCY" + "EXAMPLEKEY"
    assert sk not in scrub(f"aws_secret_access_key = {sk}") and sk not in scrub(f'"SecretAccessKey": "{sk}"')
    assert sk not in scrub(f'AWS_SECRET_ACCESS_KEY={sk}')
    path40 = "/Users/Bob/Projects/AppV2/Sources/Views2"
    assert len(path40) == 40 and scrub(f'{{"cwd":"{path40}"}}') == f'{{"cwd":"{path40}"}}'   # review #6: paths survive
    assert "hunter22" not in scrub("password: hunter22") and "pw is fine" == scrub("pw is fine")
    assert scrub("cd /tmp && cc --resume 98aedf07-3dd6-4362-91e8-859dc044c2c2") == "cd /tmp && cc --resume 98aedf07-3dd6-4362-91e8-859dc044c2c2"

# ---- the cheat sheet lists only commands that exist
with tempfile.TemporaryDirectory() as h3:
    r = run(Path(h3), "help")
    assert r.returncode == 0 and r.stdout.startswith("# claude-sync cheat sheet")
    listed = set(re.findall(r"(?:/cs|cs\.py) ([a-z-]+)", r.stdout)) - {"help"}
    known = {"status", "enable", "disable", "resume", "onboard", "profile", "scan", "redact", "hooks", "browser", "settings", "spend", "tidy", "mirror", "security"}
    assert listed <= known, listed - known
    for c in listed:   # every listed command is dispatched (unknown ones print usage and exit 1)
        src = CS.read_text()
        assert f'"{c}"' in src, c
    assert "Full cheat sheet" in run(Path(h3), "nonsense").stderr
    r = run(Path(h3), "browser", env={"CS_NO_OPEN": "1", "TMPDIR": h3})
    page = (Path(h3) / "claude-sync.html").read_text()
    for title in re.findall(r"^## (.+)$", (CS.parent / "HELP.md").read_text(), re.M):
        assert f"<h2>{title}</h2>" in page, title
    assert 'id=view-help' in page and 'href="#help" data-view=help' in page and 'id=help ' not in page and "<code>csr 98ae</code>" in page

# ---- regression tests for the independent review (each reproduced a real bug before the fix)
with tempfile.TemporaryDirectory() as h2:
    home = Path(h2).resolve()
    env = lambda **kw: {**os.environ, "HOME": str(home), **kw}
    def mk(profile_dir, folder, name, text):
        b = home / profile_dir / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(folder))
        (b / Path(name).parent).mkdir(parents=True, exist_ok=True)
        (b / name).write_text(text)
        return b
    w = home / "w"; w.mkdir()
    # #1 profiles dir symlinked to the owner's: enable must not delete anything
    (home / ".claude/projects").mkdir(parents=True, exist_ok=True)
    (home / ".claude-enterprise").mkdir()
    (home / ".claude-enterprise/projects").symlink_to(home / ".claude/projects")
    f1 = w / "one"; f1.mkdir()
    b1 = mk(".claude", f1, "s1.jsonl", f'{{"cwd":"{f1}"}}\n')
    r = run(home, "enable", f1)
    assert (b1 / "s1.jsonl").exists() and not b1.is_symlink(), r
    (home / ".claude-enterprise/projects").unlink(); (home / ".claude-enterprise/projects").mkdir()
    # #2 three profiles, two different continuations of one session: must stop, not drop one
    (home / ".config/claude-sync").mkdir(parents=True, exist_ok=True)
    (home / ".config/claude-sync/profiles.json").write_text(json.dumps({"profiles": [
        {"name": "cc", "dir": "~/.claude"}, {"name": "cc-ent", "dir": "~/.claude-enterprise"}, {"name": "cc-max", "dir": "~/.claude-max"}]}))
    f2 = w / "two"; f2.mkdir()
    mk(".claude", f2, "s.jsonl", "A\n"); mk(".claude-enterprise", f2, "s.jsonl", "A\nE\n"); mk(".claude-max", f2, "s.jsonl", "A\nMMMM\n")
    r = run(home, "enable", f2)
    assert r.returncode == 2 and "CONFLICTS" in r.stdout, r
    # same chain but each a prefix of the next: links, longest wins
    f2b = w / "chain"; f2b.mkdir()
    mk(".claude", f2b, "s.jsonl", "A\n"); mk(".claude-enterprise", f2b, "s.jsonl", "A\nB\n"); ob = mk(".claude-max", f2b, "s.jsonl", "A\nB\nC\n")
    assert run(home, "enable", f2b).returncode == 0
    assert (home / ".claude/projects" / ob.name / "s.jsonl").read_text() == "A\nB\nC\n"
    # #3 a folder in one profile where the owner has a file of that name: conflict, nothing deleted
    f3 = w / "three"; f3.mkdir()
    mk(".claude", f3, "notes", "owner file"); e3 = mk(".claude-enterprise", f3, "notes/important.md", "keep me")
    r = run(home, "enable", f3)
    assert r.returncode == 2 and (e3 / "notes/important.md").read_text() == "keep me", r
    # #7 linked in some profiles, absent in another: that is linked, not split
    f7 = w / "seven"; f7.mkdir()
    b7 = mk(".claude", f7, "abcd7777.jsonl", f'{{"cwd":"{f7}"}}\n')
    (home / ".claude-enterprise/projects" / b7.name).symlink_to(b7)
    assert "split" not in run(home, "status").stdout.split(str(f7.name))[0].splitlines()[-1]
    assert run(home, "resume", "abcd7777", "cc-ent").stdout.strip().endswith("cc-ent --resume abcd7777")
    assert run(home, "enable", f7).returncode == 0 and (home / ".claude-max/projects" / b7.name).is_symlink()
    # #4 settings backups: exact profile names, never prune another profile's or the one just made
    bk = home / ".config/claude-sync/backups"; bk.mkdir(exist_ok=True)
    for i in range(10):
        (bk / f"settings-cc-ent-2020010{i}-000000.json").write_text("{}")
    (home / ".claude/settings.json").write_text('{"a": 1}\n')
    sys.path.insert(0, str(CS.parent))
    r = subprocess.run([sys.executable, "-c", "import cs; from pathlib import Path; print(cs.backup_settings('cc', Path.home()/'.claude/settings.json'))"],
                       env=env(), capture_output=True, text=True, cwd=CS.parent)
    made = Path(r.stdout.strip())
    assert made.exists() and len(list(bk.glob("settings-cc-ent-*"))) == 10, r
    # #5 ~/.zshrc with a broken block: refuse, keep the user's lines
    zrc = home / ".zshrc"
    zrc.write_text("# >>> claude-sync profiles >>>\nIMPORTANT_USER_LINE=1\n")
    r = run(home, "profile", "add", "cc-zz", "--auth", "subscription")
    assert r.returncode != 0 and "IMPORTANT_USER_LINE=1" in zrc.read_text() and "damaged" in (r.stderr + r.stdout), r
    zrc.write_text("export KEEP=1\n")
    assert run(home, "profile", "add", "cc-zz", "--auth", "subscription").returncode == 0
    assert run(home, "profile", "add", "cc-yy", "--auth", "subscription").returncode == 0
    assert zrc.read_text().startswith("export KEEP=1\n") and zrc.read_text().count("# >>> claude-sync") == 1
    assert run(home, "profile", "add", "cc-q", "--auth", "bedrock", "--region", "us-east-1;rm", "--aws-profile", "x").returncode == 1
    # #10 hook never fails, even on odd input
    for bad in ('{"transcript_path": 123}', '[]', 'null'):
        assert subprocess.run([sys.executable, CS, "redact-hook"], input=bad, text=True, env=env()).returncode == 0
    # #12 CRLF survives redaction
    pc = home / ".claude/paste-cache"; pc.mkdir(parents=True, exist_ok=True)
    crlf = pc / "x.txt"; crlf.write_bytes(b"line one\r\nkey " + ("AKIA" + "Q" * 16).encode() + b"\r\nend\r\n")
    os.utime(crlf, (1, 1))
    run(home, "redact", "--apply")
    assert crlf.read_bytes() == b"line one\r\nkey [redacted]\r\nend\r\n"
    # short() only rewrites a real HOME prefix
    r = subprocess.run([sys.executable, "-c", "import cs, os; print(cs.short(os.path.expanduser('~') + 'by/x'))"], env=env(), capture_output=True, text=True, cwd=CS.parent)
    assert r.stdout.strip() == str(home) + "by/x", r

print("ok")

# ---- old scattered files move into ~/.config/claude-sync once, nothing overwritten
with tempfile.TemporaryDirectory() as h4:
    home = Path(h4).resolve()
    (home / ".claude").mkdir()
    (home / ".claude-sync").mkdir()
    (home / ".claude-sync/profiles.json").write_text(json.dumps({"profiles": [{"name": "cc", "dir": "~/.claude", "auth": "subscription", "launcher": "manual"}]}))
    (home / ".claude-sync-backups").mkdir()
    (home / ".claude-sync-backups/x-20200101-000000.tgz").write_text("t")
    (home / ".claude-sync-archive").mkdir()
    (home / ".claude-sync-archive/keep.txt").write_text("a")
    (home / ".zshrc.bak-cs-20200101-000000").write_text("old rc")
    assert run(home, "profile", "list").returncode == 0
    cfg = home / ".config/claude-sync"
    assert (cfg / "profiles.json").exists() and (cfg / "backups/x-20200101-000000.tgz").exists()
    assert (cfg / "archive/keep.txt").exists() and (cfg / "backups/.zshrc-20200101-000000").read_text() == "old rc"
    assert not any((home / n).exists() for n in (".claude-sync", ".claude-sync-backups", ".claude-sync-archive", ".zshrc.bak-cs-20200101-000000"))
    # a second run changes nothing, and XDG_CONFIG_HOME is honoured
    assert run(home, "profile", "list").returncode == 0
    (home / ".claude-sync-archive").mkdir()
    (home / ".claude-sync-archive/more.txt").write_text("b")
    r = run(home, "profile", "list", env={"XDG_CONFIG_HOME": str(home / "xdg")})
    assert r.returncode == 0 and (home / "xdg/claude-sync/archive/more.txt").exists()

# ---- Bedrock invocation logging: off / on / can't tell, using a fake `aws`
sys.path.insert(0, str(CS.parent))
import cs as _cs
def fake_aws(body, code=0):
    d = Path(tempfile.mkdtemp())
    (d / "aws").write_text(f"#!/bin/sh\ncat <<'EOF2'\n{body}\nEOF2\n" + ("echo 'AccessDenied: no permission' >&2\n" if code else "") + f"exit {code}\n")
    os.chmod(d / "aws", 0o755)
    return str(d) + os.pathsep + os.environ["PATH"]
_old = os.environ["PATH"]
try:
    os.environ["PATH"] = fake_aws("{}");                                                   assert _cs.bedrock_logging("us-west-2")[0] == "off"
    os.environ["PATH"] = fake_aws('{"loggingConfig": {"s3Config": {"bucketName": "b"}}}'); assert _cs.bedrock_logging("us-west-2") == ("on", "s3")
    os.environ["PATH"] = fake_aws("", 255);                                                st, why = _cs.bedrock_logging("us-west-2", "p"); assert st == "unknown" and "AccessDenied" in why
    os.environ["PATH"] = "/nonexistent";                                                   assert _cs.bedrock_logging("us-west-2")[0] == "unknown"
finally:
    os.environ["PATH"] = _old
print("ok")

# ---- bedrock access-key profile: both halves come from the secret store, nothing is written to disk
with tempfile.TemporaryDirectory() as h5:
    home = Path(h5).resolve()
    (home / ".claude").mkdir()
    bin_ = Path(tempfile.mkdtemp())
    for tool in ("secret-tool", "security"):   # fake store: answers "value-of-<service>", unless the service is listed as missing
        (bin_ / tool).write_text('#!/bin/sh\n[ -e "$FAKE_MISSING" ] && grep -qx "$3" "$FAKE_MISSING" && exit 1\necho "value-of-$3"\n')
        os.chmod(bin_ / tool, 0o755)
    (bin_ / "claude").write_text("#!/bin/sh\necho RAN; env | grep -E '^(AWS_|CLAUDE_CODE_USE)' | sort\n")
    os.chmod(bin_ / "claude", 0o755)
    (bin_ / "aws").write_text("#!/bin/sh\nexit 1\n"); os.chmod(bin_ / "aws", 0o755)
    envp = {"PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}", "AWS_PROFILE": "leak", "AWS_SESSION_TOKEN": "leak", "AWS_BEARER_TOKEN_BEDROCK": "leak"}
    assert run(home, "profile", "add", "cc-keys", "--auth", "bedrock", "--region", "eu-west-1", "--aws-keys", env=envp).returncode == 0
    reg = json.loads((home / ".config/claude-sync/profiles.json").read_text())
    assert [p for p in reg["profiles"] if p["name"] == "cc-keys"][0]["aws_keys"] == "claude-sync-cc-keys"
    rc = (home / ".zshrc").read_text()
    assert "value-of" not in rc and "AKIA" not in rc and "claude-sync-cc-keys-key-id" in rc and "claude-sync-cc-keys-secret" in rc
    assert subprocess.run(["zsh", "-n", str(home / ".zshrc")]).returncode == 0
    # the launcher itself: reads both entries, exports them, and drops every other AWS credential
    out = subprocess.run(["zsh", "-c", f"source {home}/.zshrc; cc-keys"], capture_output=True, text=True, env={**os.environ, **envp, "HOME": str(home)})
    assert "RAN" in out.stdout and "AWS_ACCESS_KEY_ID=value-of-claude-sync-cc-keys-key-id" in out.stdout, out
    assert "AWS_SECRET_ACCESS_KEY=value-of-claude-sync-cc-keys-secret" in out.stdout and "AWS_REGION=eu-west-1" in out.stdout and "CLAUDE_CODE_USE_BEDROCK=1" in out.stdout
    assert "leak" not in out.stdout, out.stdout
    # one half missing: it refuses to start Claude and says how to fix it
    (home / "missing.txt").write_text("claude-sync-cc-keys-secret\n")
    out = subprocess.run(["zsh", "-c", f"source {home}/.zshrc; cc-keys"], capture_output=True, text=True,
                         env={**os.environ, **envp, "HOME": str(home), "FAKE_MISSING": str(home / "missing.txt")})
    assert "RAN" not in out.stdout and "not found in the secret store" in out.stderr and out.returncode != 0, out
    chk = run(home, "profile", "check", "cc-keys", env=envp).stdout
    assert "access key ID" in chk and "secret access key" in chk and "✓" in chk
    # exactly one sign-in method
    r = run(home, "profile", "add", "cc-two", "--auth", "bedrock", "--region", "us-east-1", "--aws-keys", "--aws-profile", "p", env=envp)
    assert r.returncode == 1 and "exactly one" in r.stderr and not (home / ".claude-two").exists()
print("ok")

with tempfile.TemporaryDirectory() as h6:
    home = Path(h6).resolve()
    (home / ".claude").mkdir()
    bin_ = Path(tempfile.mkdtemp())
    for tool in ("secret-tool", "security", "claude", "aws"):
        (bin_ / tool).write_text("#!/bin/sh\nexit 1\n"); os.chmod(bin_ / tool, 0o755)
    # Bedrock (3) > access key + secret (3) > default region > default name > create > skip both keys > skip deny rules > skip hook
    r = subprocess.run([sys.executable, CS, "onboard"], input="\n".join(["3", "3", "", "", "y", "n", "n", "n", "n"]) + "\n", text=True, capture_output=True,
                       env={**os.environ, "HOME": str(home), "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}"})
    assert r.returncode == 0 and "added cc-bedrock" in r.stdout and "key-id" in r.stdout and "AWS secret access key" in r.stdout, r.stdout[-900:]
    assert json.loads((home / ".config/claude-sync/profiles.json").read_text())["profiles"][-1]["aws_keys"] == "claude-sync-cc-bedrock"
print("ok")
