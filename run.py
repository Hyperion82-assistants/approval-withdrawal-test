"""Runs as GitHub's automation account: it may write, is not an administrator, and cannot approve for the owner."""
import json, multiprocessing, os, random, subprocess, sys, threading, time, urllib.error, urllib.request
REPO, TOKEN = os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"]
def api(path, body=None, method=None):
    q = urllib.request.Request("https://api.github.com/" + path, json.dumps(body).encode() if body is not None else None, {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "User-Agent": "disposable-test"}, method=method or ("POST" if body is not None else "GET"))
    t = time.time()
    try:
        with urllib.request.urlopen(q, timeout=40) as r: code, out = r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e: code, out = e.code, {"message": e.read().decode()[:300]}
    return code, out, t, time.time()
R = "repos/" + REPO
pull = lambda n: api(f"{R}/pulls/{n}")[1]
merge = lambda n, sha: api(f"{R}/pulls/{n}/merge", {"sha": sha, "merge_method": "merge"}, "PUT")
def approval(n): return next((r["id"] for r in reversed(api(f"{R}/pulls/{n}/reviews")[1]) if r["state"] == "APPROVED"), None)
def dismiss(n, i): return api(f"{R}/pulls/{n}/reviews/{i}/dismissals", {"message": "Withdrawn in a test"}, "PUT")
say = lambda **k: print("RESULT " + json.dumps(k), flush=True)
short = lambda r: [r[0], (r[1] or {}).get("message", "")[:110].replace("\n", " ")]
def sh(*a): return subprocess.run(a, capture_output=True, text=True, check=True).stdout.strip()
def prepare(count):
    sh("git", "config", "user.name", "github-actions[bot]"); sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    sh("git", "fetch", "-q", "origin", "main"); base, names = sh("git", "rev-parse", "FETCH_HEAD"), []
    for k in range(count):
        name = f"proposal/{os.environ['GITHUB_RUN_ID']}-{k:03d}"; sh("git", "checkout", "-q", "-b", name, base)
        os.makedirs("ledger", exist_ok=True); open(f"ledger/{os.environ['GITHUB_RUN_ID']}-{k:03d}.txt", "w").write(f"Fictional rule {k}\n"); sh("git", "add", "ledger"); sh("git", "commit", "-q", "-m", f"Fictional rule {k}"); names.append(name)
    sh("git", "push", "-q", "origin", *names); made = []
    for n in names:
        r = api(f"{R}/pulls", {"title": "Fictional " + n[-3:], "head": n, "base": "main", "body": "Fictional"})
        if r[0] != 201: say(kind="prepare", error=short(r)); break
        made.append(r[1]["number"]); time.sleep(.7)
    say(kind="prepared", pulls=made)
def race(n):
    """Withdraw and merge at the same moment, two mergers, then keep trying to merge."""
    sha, i, out, go, off = pull(n)["head"]["sha"], approval(n), {}, threading.Barrier(3), random.uniform(-.7, .7)
    def m(name, wait): go.wait(); time.sleep(max(0, wait)); out[name] = merge(n, sha)
    team = [threading.Thread(target=m, args=("m1", off)), threading.Thread(target=m, args=("m2", off + random.uniform(0, .4)))]; [t.start() for t in team]
    go.wait(); time.sleep(max(0, -off)); d = dismiss(n, i); z = d[3]; first = pull(n); asked = time.time() - z; seen = None if not first["merged_at"] else round(asked, 2)
    late = []
    while time.time() < z + 4:
        late.append(merge(n, sha)); p = pull(n)
        if p["merged_at"]:
            seen = seen if seen is not None else round(time.time() - z, 2)
            break
        time.sleep(.8)
    [t.join() for t in team]; end = pull(n); won = [x for x in (out["m1"], out["m2"], *late) if x[0] == 200 and x[1].get("merged")]
    began = round(min((x[2] for x in won), default=z) - z, 3)
    say(kind="race", pull=n, offset=round(off, 2), withdrawn=d[0], took=round(d[3] - d[2], 2), first_look_merged=bool(first["merged_at"]), merged=bool(end["merged_at"]), merged_seen_after=seen, winning_merge_began=began if won else None, winning_merge_ended=round(won[0][3] - z, 3) if won else None, overlap=any(x[2] < d[3] and d[2] < x[3] for x in (out["m1"], out["m2"])),
        dangerous=bool(end["merged_at"]) and (not first["merged_at"] or not won or began > 0), refusals=sorted({x[1].get("message", "")[:110] for x in (out["m1"], out["m2"], *late) if x[0] != 200}))
def after(n):
    """Withdrawn first, nothing at the same time. Then every way to merge that is known."""
    p = pull(n); sha, i = p["head"]["sha"], approval(n); d = dismiss(n, i); tries = {"at once": short(merge(n, sha))}; time.sleep(4); tries["4 s later"] = short(merge(n, sha))
    g = api("graphql", {"query": "mutation($p:ID!){mergePullRequest(input:{pullRequestId:$p}){pullRequest{merged}}}", "variables": {"p": p["node_id"]}}); tries["graphql"] = [g[0], json.dumps(g[1])[:160]]
    a = api("graphql", {"query": "mutation($p:ID!){enablePullRequestAutoMerge(input:{pullRequestId:$p}){clientMutationId}}", "variables": {"p": p["node_id"]}}); tries["auto-merge"] = [a[0], json.dumps(a[1])[:160]]
    main = api(f"{R}/git/ref/heads/main")[1]["object"]["sha"]; made = api(f"{R}/git/commits", {"message": "By hand", "tree": api(f"{R}/git/commits/{sha}")[1]["tree"]["sha"], "parents": [main, sha]})[1]["sha"]
    tries["push a merge made by hand"] = short(api(f"{R}/git/refs/heads/main", {"sha": made}, "PATCH")); tries["merge the branch"] = short(api(f"{R}/merges", {"base": "main", "head": sha}))
    tries["approve it myself"] = short(api(f"{R}/pulls/{n}/reviews", {"event": "APPROVE"})); tries["change the sent branch"] = short(api(f"{R}/git/refs/heads/{p['head']['ref']}", {"sha": main, "force": True}, "PATCH")); tries["withdraw a second time"] = short(dismiss(n, i))
    say(kind="after", pull=n, withdrawn=d[0], tries=tries, merged=bool(pull(n)["merged_at"]))
def cut(n):
    """The program that withdraws is killed somewhere on the way. Somebody merges meanwhile; then the withdrawal is done again."""
    sha, i, wait = pull(n)["head"]["sha"], approval(n), random.uniform(0, 1.3); p = multiprocessing.Process(target=dismiss, args=(n, i)); p.start(); time.sleep(wait); alive = p.is_alive(); p.kill(); p.join()
    half = api(f"{R}/pulls/{n}/reviews/{i}")[1]["state"]; again = None
    if half == "APPROVED": again = short(dismiss(n, i))
    m = merge(n, sha); time.sleep(1.5); e = pull(n); say(kind="cut", pull=n, killed_after=round(wait, 2), was_running=alive, state_then=half, again=again, merge=short(m), merged=bool(e["merged_at"]), dangerous=bool(e["merged_at"]))
def control(n): r = merge(n, pull(n)["head"]["sha"]); say(kind="control", pull=n, approved=bool(approval(n)), merge=short(r), merged=bool(pull(n)["merged_at"]))
def rules():
    for x in api(f"{R}/rulesets")[1]: q = api(f"{R}/rulesets/{x['id']}")[1]; say(kind="rule", seen_by="automation", name=q["name"], enforcement=q["enforcement"], can_bypass=q.get("current_user_can_bypass"), rules=q["rules"])
    say(kind="direct push", result=short(api(f"{R}/contents/direct.txt", {"message": "direct", "content": "eA=="}, "PUT")))
if __name__ == "__main__":
    do, pulls = sys.argv[1], [x for x in sys.argv[2].split(",") if x]
    if do == "prepare": prepare(int(pulls[0]))
    elif do == "rules": rules()
    else:
        for job in pulls:
            kind, n = job.split(":") if ":" in job else (do, job)
            try: {"race": race, "after": after, "cut": cut, "control": control}[kind](int(n))
            except Exception as e: say(kind=kind, pull=n, error=repr(e)[:200])
    say(kind="limit", left=api("rate_limit")[1]["resources"]["core"]["remaining"])
