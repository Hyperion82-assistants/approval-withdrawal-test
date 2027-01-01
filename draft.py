"""Does marking a request as a draft stop merges while the approval stays as it is? And may a writer who is not an administrator do it?"""
import random, sys, threading, time
from run import R, api, pull, merge, approval, short, say
def draft(n, on=True):
    k = "convertPullRequestToDraft" if on else "markPullRequestReadyForReview"
    return api("graphql", {"query": f"mutation($p:ID!){{{k}(input:{{pullRequestId:$p}}){{pullRequest{{isDraft}}}}}}", "variables": {"p": pull(n)["node_id"]}})
for k, n in enumerate(map(int, sys.argv[1].split(","))):
    p = pull(n); sha = p["head"]["sha"]; had = approval(n)
    if k < 4:
        d = draft(n); tries = [short(merge(n, sha))]; time.sleep(3); tries += [short(merge(n, sha)), short(api(f"{R}/merges", {"base": "main", "head": sha}))]
        api(f"{R}/pulls/{n}", {"state": "closed"}, "PATCH"); tries.append(short(merge(n, sha))); say(kind="draft", pull=n, answer=str(d[1])[:120], approved_before=bool(had), approved_after=bool(approval(n)), tries=tries, merged=bool(pull(n)["merged_at"]))
    else:
        out, off = {}, random.uniform(-.8, .8); t = threading.Thread(target=lambda: (time.sleep(max(0, off)), out.update(m=merge(n, sha)))); t.start(); time.sleep(max(0, -off)); d = draft(n); z = d[3]; late = []
        while time.time() < z + 4: late.append(merge(n, sha)[0]); time.sleep(.7)
        t.join(); e = pull(n); say(kind="race", pull=n, offset=round(off, 2), first=short(out["m"]), began_after=round(out["m"][2] - z, 2), late=late, merged=bool(e["merged_at"]), draft=e["draft"], approved_after=bool(approval(n)))
