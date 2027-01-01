"""Only the service may update main, and it still needs the founder's approval. argv: approved,unapproved"""
import sys
from run import R, api, pull, merge, approval, short, say
ok, no = map(int, sys.argv[1].split(","))
sha = lambda n: pull(n)["head"]["sha"]
main = lambda: api(f"{R}/git/ref/heads/main")[1]["object"]["sha"]
a = main(); say(kind="service, not approved", pull=no, approved=bool(approval(no)), answer=short(merge(no, sha(no))), main_moved=main() != a)
say(kind="service, direct push", answer=short(api(f"{R}/git/refs/heads/main", {"sha": sha(no), "force": False}, "PATCH")), main_moved=main() != a)
say(kind="service, direct merge", answer=short(api(f"{R}/merges", {"base": "main", "head": sha(no)})), main_moved=main() != a)
say(kind="service, direct file", answer=short(api(f"{R}/contents/x.txt", {"message": "x", "content": "eA=="}, "PUT")), main_moved=main() != a)
say(kind="service, approved", pull=ok, approved=bool(approval(ok)), answer=short(merge(ok, sha(ok))), merged=bool(pull(ok)["merged_at"]))
