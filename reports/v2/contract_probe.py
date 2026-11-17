#!/usr/bin/env python3
"""Legacy-contract probe: replay one fixed scenario of HTTP calls (the Rails 7.0
app's own routes and payload shapes) against an implementation and record each
step's status + normalized body. `compare` diffs a run against the Rails baseline.

usage: contract_probe.py run <name> <base_url>   -> results/contract-<name>.json
       contract_probe.py compare <baseline> <other>...
"""
import json, random, re, sys, urllib.request, urllib.error

OUT = "/home/user/run/results"


def call(base, method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    if token:
        req.add_header("Authorization", f"Token {token}")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    except Exception as e:  # connection refused etc.
        return 0, {"_error": type(e).__name__}
    if status in (301, 302, 303, 307, 308):
        return status, None
    try:
        return status, json.loads(raw) if raw.strip() else None
    except Exception:
        return status, {"_nonjson": raw[:80].decode(errors="replace")}


def norm(v, uid):
    """Replace run-specific values so two systems' bodies can be compared."""
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            lk = k.lower()
            if lk in ("createdat", "updatedat", "created_at", "updated_at"):
                out[k] = "<ts>" if x else x
            elif lk in ("id", "user_id", "article_id", "author_id"):
                out[k] = "<id>" if x is not None else None
            elif lk == "token":
                out[k] = "<jwt>" if x else x
            elif lk in ("password", "password_digest"):
                out[k] = "<secret>" if x else x
            else:
                out[k] = norm(x, uid)
        return out
    if isinstance(v, list):
        return [norm(x, uid) for x in v]
    if isinstance(v, str):
        v = v.replace(uid, "<uid>")
        if re.fullmatch(r"[\w-]+\.[\w-]+\.[\w-]+", v) and len(v) > 40:
            return "<jwt>"
    return v


def scenario(base):
    uid = f"{random.randint(0, 99999):05d}"
    steps = []
    ctx = {}

    def step(name, method, path, body=None, who=None, capture=None):
        class D(dict):
            def __missing__(self, k): return "missing-" + k
        status, resp = call(base, method, path.format_map(D(ctx)), body, ctx.get(who) if who else None)
        if capture:
            try:
                ctx.update(capture(resp))
            except Exception:
                pass
        steps.append({"step": name, "req": f"{method} {path}", "status": status, "body": norm(resp, uid)})

    a = {"username": f"alice{uid}", "email": f"alice{uid}@x.io", "password": "secret123"}
    b = {"username": f"bob{uid}", "email": f"bob{uid}@x.io", "password": "secret123"}
    # --- users / auth
    step("register alice", "POST", "/api/users", {"user": a})
    step("register bob", "POST", "/api/users", {"user": b})
    step("register duplicate email", "POST", "/api/users", {"user": {**a, "username": f"other{uid}"}})
    step("register missing password", "POST", "/api/users", {"user": {"username": f"np{uid}", "email": f"np{uid}@x.io"}})
    step("login alice (top-level)", "POST", "/api/auth/login", {"email": a["email"], "password": a["password"]},
         capture=lambda r: {"ta": r.get("token") or r.get("user", {}).get("token")})
    step("login bob (top-level)", "POST", "/api/auth/login", {"email": b["email"], "password": b["password"]},
         capture=lambda r: {"tb": r.get("token") or r.get("user", {}).get("token")})
    # Not compared: if the legacy login route gave no token (a spec-following system),
    # fetch one through the RealWorld route so later steps still exercise shared routes.
    for key, u in (("ta", a), ("tb", b)):
        if not ctx.get(key):
            _, r = call(base, "POST", "/api/users/login", {"user": {"email": u["email"], "password": u["password"]}})
            if isinstance(r, dict) and isinstance(r.get("user"), dict) and r["user"].get("token"):
                ctx[key] = r["user"]["token"]; ctx["fallback_login"] = True
    step("login wrong password", "POST", "/api/auth/login", {"email": a["email"], "password": "nope"})
    step("login spec-style nested", "POST", "/api/users/login", {"user": {"email": a["email"], "password": a["password"]}})
    step("current user", "GET", "/api/user", who="ta")
    step("current user no token", "GET", "/api/user")
    step("current user bad token", "GET", "/api/user", who="bogus")
    step("update user bio", "PUT", "/api/user", {"user": {"bio": "hi there"}}, who="ta")
    step("show user by id-ish", "GET", f"/api/users/alice{uid}", who="ta")
    # --- profiles
    step("profile anon", "GET", f"/api/profiles/bob{uid}")
    step("profile unknown", "GET", "/api/profiles/nobody_here_zz")
    step("follow bob", "POST", f"/api/profiles/bob{uid}/follow", who="ta")
    step("profile after follow (auth)", "GET", f"/api/profiles/bob{uid}", who="ta")
    step("unfollow bob", "DELETE", f"/api/profiles/bob{uid}/follow", who="ta")
    step("follow no auth", "POST", f"/api/profiles/bob{uid}/follow")
    # --- articles
    art = {"title": f"Hello {uid}", "description": "desc", "body": "body", "tagList": [f"t{uid}", "common"]}
    step("create article", "POST", "/api/articles", {"article": art}, who="ta",
         capture=lambda r: {"slug": r["article"]["slug"]})
    step("create article no auth", "POST", "/api/articles", {"article": art})
    step("create article missing title", "POST", "/api/articles", {"article": {"description": "d", "body": "b"}}, who="ta")
    step("get article anon", "GET", "/api/articles/{slug}")
    step("get article unknown slug", "GET", "/api/articles/no-such-slug-zz")
    step("update article by owner", "PUT", "/api/articles/{slug}", {"article": {"description": "changed"}}, who="ta")
    step("update article by other", "PUT", "/api/articles/{slug}", {"article": {"description": "hijack"}}, who="tb")
    step("list by tag", "GET", f"/api/articles?tag=t{uid}")
    step("list by author", "GET", f"/api/articles?author=alice{uid}")
    step("list limit only", "GET", f"/api/articles?author=alice{uid}&limit=1")
    step("list limit+offset", "GET", f"/api/articles?author=alice{uid}&limit=1&offset=0")
    # --- favorites
    step("favorite by bob", "POST", "/api/articles/{slug}/favorite", who="tb")
    step("list favorited by bob", "GET", f"/api/articles?favorited=bob{uid}")
    step("unfavorite by bob", "DELETE", "/api/articles/{slug}/favorite", who="tb")
    # --- feed (bob follows alice; alice follows nobody now)
    step("bob follows alice", "POST", f"/api/profiles/alice{uid}/follow", who="tb")
    step("feed for bob", "GET", "/api/articles/feed", who="tb")
    step("feed for alice", "GET", "/api/articles/feed", who="ta")
    # --- comments
    step("add comment", "POST", "/api/articles/{slug}/comments", {"comment": {"body": "nice"}}, who="tb",
         capture=lambda r: {"cid": (r.get("comment") or r).get("id")})
    step("add comment flat body", "POST", "/api/articles/{slug}/comments", {"body": "flat"}, who="tb",
         capture=lambda r: {"cid2": (r.get("comment") or r).get("id")})
    step("list comments", "GET", "/api/articles/{slug}/comments")
    step("delete comment by non-author", "DELETE", "/api/articles/{slug}/comments/{cid2}", who="ta")
    step("delete comment by author", "DELETE", "/api/articles/{slug}/comments/{cid2}", who="tb")
    # --- tags + cleanup
    step("tags", "GET", "/api/tags")
    step("delete article by other", "DELETE", "/api/articles/{slug}", who="tb")
    step("delete article by owner", "DELETE", "/api/articles/{slug}", who="ta")
    step("get deleted article", "GET", "/api/articles/{slug}")
    return steps


def shape(v):
    """Body shape: keys and value types, ignoring values (lists by first element)."""
    if isinstance(v, dict):
        return {k: shape(x) for k, x in sorted(v.items())}
    if isinstance(v, list):
        return [shape(v[0])] if v else []
    return type(v).__name__


def main():
    if sys.argv[1] == "run":
        name, base = sys.argv[2], sys.argv[3].rstrip("/")
        steps = scenario(base)
        json.dump(steps, open(f"{OUT}/contract-{name}.json", "w"), indent=1)
        print(f"{name}: {len(steps)} steps -> {OUT}/contract-{name}.json")
    else:
        base = json.load(open(f"{OUT}/contract-{sys.argv[2]}.json"))
        others = {n: json.load(open(f"{OUT}/contract-{n}.json")) for n in sys.argv[3:]}
        summary = {}
        rows = []
        for i, s in enumerate(base):
            row = {"step": s["step"], "req": s["req"], sys.argv[2]: s["status"]}
            for n, o in others.items():
                t = o[i]
                st = t["status"] == s["status"]
                ex = st and t["body"] == s["body"]
                sh = st and shape(t["body"]) == shape(s["body"])
                verdict = "exact" if ex else "shape" if sh else "status" if st else "differs"
                row[n] = f"{t['status']} {verdict}"
                summary.setdefault(n, {}).setdefault(verdict, 0)
                summary[n][verdict] += 1
            rows.append(row)
        json.dump({"rows": rows, "summary": summary}, open(f"{OUT}/contract-compare.json", "w"), indent=1)
        for r in rows:
            print(f"{r['step'][:34]:34} {r[sys.argv[2]]:>4} | " + " | ".join(f"{n}: {r[n]}" for n in others))
        print(json.dumps(summary))


if __name__ == "__main__":
    main()
