"""One book, written in turn. Carrying out a request and cancelling are both entries; each can only be added directly after the last entry its writer has read.
carry:  read; cancelled? then leave it. Else add "carrying out", merge, add the outcome.
cancel: add "cancelled" at once. If a "carrying out" before it has no outcome yet, wait for it; if none comes, withdraw the approval, wait longer than GitHub lets any request last, look, and add the outcome. Only then give the receipt."""
import json, os, random, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from run import R, api, pull, merge, dismiss, approval, short, say
LIMIT = 11
def book(n):
    at = head = api(f"{R}/git/ref/heads/book-{n}")[1]["object"]["sha"]; out = []
    while True:
        c = api(f"{R}/git/commits/{at}")[1]
        if not c["message"].startswith("{"): return head, c["tree"]["sha"], out[::-1]
        out.append(json.loads(c["message"])); at = c["parents"][0]["sha"]
def add(n, head, tree, **entry):   # True only if nothing was added since `head` was read
    sha = api(f"{R}/git/commits", {"message": json.dumps(entry), "tree": tree, "parents": [head]})[1]["sha"]
    r = api(f"{R}/git/refs/heads/book-{n}", {"sha": sha, "force": False}, "PATCH")
    return r[0] == 200 or any(e.get("id") == entry["id"] for e in book(n)[2])   # an unclear answer: look whether it is there
open_claim = lambda es: next((e["id"] for e in es if e["do"] == "carry" and not any(o["do"] == "outcome" and o["of"] == e["id"] for o in es)), None)
def outcome(n, claim, by):
    while True:
        h, t, es = book(n)
        if open_claim(es) != claim: return
        if add(n, h, t, id=f"o-{by}-{time.time()}", do="outcome", of=claim, landed=bool(pull(n)["merged_at"])): return
def settle(n, claim, patience):
    end = time.time() + patience
    while time.time() < end:
        if open_claim(book(n)[2]) != claim: return "normal"
        time.sleep(.5)
    i = approval(n)
    if i: dismiss(n, i)
    time.sleep(LIMIT); outcome(n, claim, "recovery"); return "recovered"
def carry(n, me):
    for _ in range(9):
        h, t, es = book(n)
        if any(e["do"] == "cancel" for e in es): return "held"
        if open_claim(es): settle(n, open_claim(es), 6); continue
        if pull(n)["merged_at"]: return "landed"
        if add(n, h, t, id=me, do="carry"): break
    else: return "gave up"
    sha = pull(n)["head"]["sha"]
    for k in range(4):
        r = merge(n, sha)
        if r[0] == 200 or "Base branch" not in str(r[1]): break
        time.sleep(1)
    outcome(n, me, "carrier"); return "landed" if r[0] == 200 else str(short(r))[:90]
def cancel(n, me):
    while True:
        h, t, es = book(n)
        if any(e["id"] == me for e in es) or add(n, h, t, id=me, do="cancel"): break
    es = book(n)[2]; before = es[:next(k for k, e in enumerate(es) if e["id"] == me)]; c = open_claim(before); how = None
    if c and open_claim(es) == c: how = settle(n, c, 6)
    return {"receipt": "in force before it" if pull(n)["merged_at"] else "stopped", "settled": how}
def child(what, n, me): return subprocess.Popen([sys.executable, "order.py", what, str(n), me], stdout=subprocess.PIPE, text=True)
def told(p):
    o = p.communicate()[0]; l = [x for x in o.splitlines() if x.startswith("TOLD ")]; return json.loads(l[-1][5:]) if l else None
def round_(job):
    kind, n = job.split(":"); n = int(n); main = api(f"{R}/git/ref/heads/main")[1]["object"]["sha"]; api(f"{R}/git/refs", {"ref": f"refs/heads/book-{n}", "sha": main}); off, killed = random.uniform(-1.5, 2.5), None
    try:
        if off > 0: a = child("carry", n, "carry-1"); time.sleep(off); b = child("cancel", n, "cancel-1")
        else: b = child("cancel", n, "cancel-1"); time.sleep(-off); a = child("carry", n, "carry-1")
        if kind in ("killcarry", "killcancel"):
            p = a if kind == "killcarry" else b; killed = round(random.uniform(.3, 3.5), 2); time.sleep(killed); was = p.poll() is None; p.kill(); killed = (killed, "was running" if was else "had finished")
        first = told(b); ra = told(a); again = told(child("cancel", n, "cancel-1")) if kind == "killcancel" else None; receipt = again or first
        at_receipt = bool(pull(n)["merged_at"]); later = told(child("carry", n, "carry-2")); time.sleep(4); landed = bool(pull(n)["merged_at"]); es = book(n)[2]; pos = [e["do"] for e in es]
        ok = bool(receipt) and (receipt["receipt"] == "stopped") == (not landed) and pos.count("cancel") == 1 and "carry" not in pos[pos.index("cancel"):] and not open_claim(es) and (not first or first["receipt"] == receipt["receipt"] or kind != "killcancel")
        say(kind=kind, pull=n, ok=ok, offset=round(off, 1), killed=killed, carrier=ra, receipt=receipt, landed=landed, landed_at_receipt=at_receipt, carried_again=later, book=pos)
    except Exception as e: say(kind=kind, pull=n, ok=False, error=repr(e)[:300])
if __name__ == "__main__":
    if sys.argv[1] in ("carry", "cancel"): print("TOLD " + json.dumps({"carry": carry, "cancel": cancel}[sys.argv[1]](int(sys.argv[2]), sys.argv[3])), flush=True)
    else:
        with ThreadPoolExecutor(5) as p: list(p.map(round_, sys.argv[1].split(",")))
