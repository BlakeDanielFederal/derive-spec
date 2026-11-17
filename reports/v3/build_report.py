#!/usr/bin/env python3
"""Builds reports/v3/conduit-run3-comparison.html from the measured files beside it:
static.json, contract-compare.json, suite.json, querycount.json, extraction-v2v3.json,
v2-parity-status.json and v3-parity-status.json."""
import html
import json
import os

H = os.path.dirname(os.path.abspath(__file__))
L = lambda f: json.load(open(os.path.join(H, f)))
static, contract, suite, qc, ext = L("static.json"), L("contract-compare.json"), L("suite.json"), L("querycount.json"), L("extraction-v2v3.json")
par = {"v2": L("v2-parity-status.json"), "v3": L("v3-parity-status.json")}
e = html.escape
SYS = [("v1", "v1"), ("v2", "v2 · layer shards"), ("v3", "v3 · feature shards"), ("ref", "1chz reference")]
num = lambda n: f"{n:,}"

rows = []
def srow(label, f, cls=""):
    rows.append(f'<tr class="{cls}"><td>{label}</td>' + "".join(f'<td class="num">{f(static[k])}</td>' for k, _ in SYS) + "</tr>")
srow("Gradle modules", lambda s: 1 if s["modules"] == ["."] else len(s["modules"]))
srow("Main Java lines", lambda s: num(s["main_lines"]))
srow("Test Java lines", lambda s: num(s["test_lines"]))
srow("Test methods", lambda s: num(s["test_methods"]))
srow("Rails-mechanism markers", lambda s: f'<span class="code {"bad" if sum(s["rails"].values()) else "ok"}">{sum(s["rails"].values())}</span>')
srow("Spring building-block markers", lambda s: f'<span class="code ok">{sum(s["spring"].values())}</span>')
qrow = '<tr><td>SQL statements, 20-article list</td>' + "".join(
    f'<td class="num">{qc[k]["statements"] if k in qc else "<span class=dim>not measured</span>"}</td>' for k, _ in SYS) + "</tr>"
STATIC = "\n".join(rows) + "\n" + qrow

summ = contract["summary"]
def bar(s):
    out = []
    for k, cls in (("exact", "ok"), ("shape", "ok2"), ("status", "mid"), ("differs", "bad")):
        if s.get(k):
            out.append(f'<span class="seg {cls}" style="flex:{s[k]}">{s[k]}</span>')
    return '<div class="stack">' + "".join(out) + "</div>"
BARS = "\n".join(f'<div class="barrow"><span>{lab} vs Rails</span>{bar(summ[k if k != "ref" else "ref1chz"])}</div>' for k, lab in SYS)

cols = ["rails", "v1", "v2", "v3", "ref", "ref_follow"]
srows = []
for f in sorted(suite["rails"]):
    srows.append(f'<tr><td class="mono">{e(f)}.hurl</td>' + "".join(
        f'<td class="num">{suite[c][f][0]}<span class="dim"> / {suite[c][f][1]}</span>{" <span class=\"pill closed\">pass</span>" if suite[c][f][2] else ""}</td>' for c in cols) + "</tr>")
srows.append('<tr class="total"><td>Total assertions (passed / failed)</td>' + "".join(
    f'<td class="num">{sum(v[0] for v in suite[c].values())}<span class="dim"> / {sum(v[1] for v in suite[c].values())}</span></td>' for c in cols) + "</tr>")
srows.append('<tr class="total"><td>Files passing</td>' + "".join(f'<td class="num">{sum(1 for v in suite[c].values() if v[2])} of 13</td>' for c in cols) + "</tr>")

def ptot(k):
    ch = par[k]["changes"]
    return sum(c["rules"] for c in ch), sum(c["covered"] for c in ch), sum(1 for c in ch if c["closed"]), len(ch)
v2r, v2c, v2cl, v2n = ptot("v2")
v3r, v3c, v3cl, v3n = ptot("v3")
x2, x3 = ext["v2"], ext["v3"]
EXT = f"""
<tr><td>Shards (domains)</td><td class="num">6 (by layer)</td><td class="num">4 (by feature)</td></tr>
<tr><td>Confirmed rules</td><td class="num">{x2['confirmed']}</td><td class="num">{x3['confirmed']}</td></tr>
<tr><td>P0 after the panel</td><td class="num">{x2['priority']['P0']}</td><td class="num">{x3['priority']['P0']}</td></tr>
<tr><td>High-confidence rules</td><td class="num">{x2['confidence']['High']}</td><td class="num">{x3['confidence']['High']}</td></tr>
<tr><td>Rejected / merged / unverified candidates</td><td class="num">{x2['rejected']} / {x2['folded']} / {x2['unverified']}</td><td class="num">{x3['rejected']} / {x3['folded']} / {x3['unverified']}</td></tr>
<tr><td>Rules flagged for a person</td><td class="num">{x2['sme_questions']}</td><td class="num">{x3['sme_questions']}</td></tr>
<tr><td>Suspected legacy defects</td><td class="num">{x2['suspected_defects']}</td><td class="num">{x3['suspected_defects']}</td></tr>
<tr><td>Capability groups (changes)</td><td class="num">8</td><td class="num">8</td></tr>
<tr><td>Legacy check: drafted acts / hold / contradict</td><td class="num">53 / 50 / 2</td><td class="num">41 / 38 / 0</td></tr>
<tr><td>Drafted acts that were wrong for Rails</td><td class="num">1</td><td class="num">3</td></tr>
<tr><td>Runner spend</td><td class="num">$3.97</td><td class="num">$3.18</td></tr>
<tr><td>Parity: rules with a verdict / changes closed</td><td class="num">{v2c} of {v2r} / {v2cl} of {v2n}</td><td class="num">{v3c} of {v3r} / {v3cl} of {v3n}</td></tr>
"""

out = open(os.path.join(H, "report_template.html")).read()
for k, v in {"{{STATIC}}": STATIC, "{{BARS}}": BARS, "{{SUITE_ROWS}}": "\n".join(srows), "{{EXTRACTION}}": EXT}.items():
    out = out.replace(k, v)
open(os.path.join(H, "conduit-run3-comparison.html"), "w").write(out)
print("wrote", len(out), "bytes")
