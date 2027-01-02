"""A third identity: approves the given request, and sends one of its own. Made-up content."""
import json,os,subprocess,sys,random
R="repos/"+os.environ["GITHUB_REPOSITORY"]
def g(p,b=None): r=subprocess.run(["gh","api",R+p]+(["--input","-"] if b else []),input=json.dumps(b).encode() if b else None,capture_output=True); print(p,r.returncode,r.stderr.decode()[:200] if r.returncode else ""); return json.loads(r.stdout or b"null")
if sys.argv[1]!="0": g(f"/pulls/{sys.argv[1]}/reviews",{"event":"APPROVE","body":"third identity, made up"})
m=g("/git/ref/heads/main")["object"]["sha"]; k=f"third-{random.randrange(10**8)}"; t=g(f"/commits/{m}")["commit"]["tree"]["sha"]; t=g("/git/trees",{"base_tree":t,"tree":[{"path":f"try/{k}.txt","mode":"100644","type":"blob","content":k}]})["sha"]; c=g("/git/commits",{"message":k,"tree":t,"parents":[m]})["sha"]; g("/git/refs",{"ref":"refs/heads/proposal/x"+k,"sha":c}); g("/pulls",{"title":"Third identity "+k,"head":"proposal/x"+k,"base":"main","body":"made up"})
