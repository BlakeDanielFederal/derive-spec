#!/usr/bin/env python3
"""Builds reports/conduit-port-comparison.html from the measured result files.

Inputs (all in reports/): contract-compare.json (legacy-contract probe),
suite-final.json (official RealWorld hurl suite), parity-status.json
(ds2 parity status of the port). Every number on the page comes from them or
from the static counts below, which were taken with find/wc and the Gradle
JUnit XML on 2026-11-16.
"""
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
contract = json.load(open(os.path.join(HERE, "contract-compare.json")))
suite = json.load(open(os.path.join(HERE, "suite-final.json")))
parity = json.load(open(os.path.join(HERE, "parity-status.json")))
e = html.escape

# ---- parity per change
NOT_OBSERVABLE = {
    "ruby-on-rails-realworld-example-app-setup": "seeds, signing-secret source, API-only internals, Rails defaults",
    "user-account-management": "user deletion (legacy has no endpoint)",
    "production-runtime-configuration": "production-only settings; legacy runs in development",
    "development-and-test-environment-configuration": "boot/reload/logging settings",
    "application-server-and-mailer-defaults": "Puma, mailer and storage defaults",
}
prow = []
tot_r = tot_c = 0
for c in sorted(parity["changes"], key=lambda c: (not c.get("bootstrap"), c["change"])):
    name = c["change"][len("derive-"):]
    r, cov = c["rules"], c["covered"]
    tot_r += r
    tot_c += cov
    state = "closed" if c["closed"] else ("partial" if cov else "tests")
    label = {"closed": "Closed on parity", "partial": "Partly HTTP-observable", "tests": "JUnit only"}[state]
    pct = 100 * cov / r
    note = NOT_OBSERVABLE.get(name, "") if cov < r else ""
    prow.append(
        f'<tr><td class="mono">{e(name)}</td><td class="num">{r}</td><td class="num">{cov}</td>'
        f'<td><div class="meter" role="img" aria-label="{cov} of {r} keys same"><span style="width:{pct:.1f}%"></span></div></td>'
        f'<td><span class="pill {state}">{label}</span>{f"<div class=sub>{e(note)}</div>" if note else ""}</td></tr>'
    )

# ---- contract probe
summ = contract["summary"]


def bar(s, total=45):
    parts = []
    for k, cls, lab in (("exact", "ok", "status and body"), ("shape", "ok2", "status and body shape"),
                        ("status", "mid", "status only"), ("differs", "bad", "different status")):
        n = s.get(k, 0)
        if n:
            parts.append(f'<span class="seg {cls}" style="flex:{n}" title="{n} {lab}">{n}</span>')
    return '<div class="stack">' + "".join(parts) + "</div>"


crow = []
for r in contract["rows"]:
    def cell(v):
        st, verdict = v.split(" ", 1)
        cls = {"exact": "ok", "shape": "ok2", "status": "mid", "differs": "bad"}[verdict]
        return f'<td class="num"><span class="code {cls}">{st}</span></td>'
    crow.append(
        f'<tr><td>{e(r["step"])}</td><td class="mono small">{e(r["req"])}</td>'
        f'<td class="num"><span class="code base">{r["rails"]}</span></td>{cell(r["port"])}{cell(r["ref1chz"])}</tr>'
    )

# ---- official suite
srow = []
tot = {k: [0, 0] for k in suite}
files_pass = {k: 0 for k in suite}
for f in sorted(suite["rails"]):
    cells = []
    for k in ("rails", "port", "ref_strict", "ref_follow"):
        ok, bad, success = suite[k][f]
        tot[k][0] += ok
        tot[k][1] += bad
        files_pass[k] += 1 if success else 0
        mark = '<span class="pill closed">pass</span>' if success else ""
        cells.append(f'<td class="num">{ok}<span class="dim"> / {bad}</span> {mark}</td>')
    srow.append(f'<tr><td class="mono">{e(f)}.hurl</td>{"".join(cells)}</tr>')
srow.append(
    '<tr class="total"><td>Total (assertions passed / failed)</td>'
    + "".join(f'<td class="num">{tot[k][0]}<span class="dim"> / {tot[k][1]}</span></td>' for k in ("rails", "port", "ref_strict", "ref_follow"))
    + "</tr>"
)
srow.append(
    '<tr class="total"><td>Files passing</td>'
    + "".join(f'<td class="num">{files_pass[k]} of 13</td>' for k in ("rails", "port", "ref_strict", "ref_follow"))
    + "</tr>"
)

TEMPLATE = open(os.path.join(HERE, "report_template.html")).read()
out = (TEMPLATE
       .replace("{{PARITY_ROWS}}", "\n".join(prow))
       .replace("{{PARITY_TOTAL}}", f"{tot_c} of {tot_r}")
       .replace("{{BAR_PORT}}", bar(summ["port"]))
       .replace("{{BAR_REF}}", bar(summ["ref1chz"]))
       .replace("{{BAR_RAILS}}", bar(summ["rails2"]))
       .replace("{{CONTRACT_ROWS}}", "\n".join(crow))
       .replace("{{SUITE_ROWS}}", "\n".join(srow)))
open(os.path.join(HERE, "conduit-port-comparison.html"), "w").write(out)
print("wrote conduit-port-comparison.html", len(out), "bytes")
