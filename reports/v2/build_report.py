#!/usr/bin/env python3
"""Builds reports/v2/conduit-v2-comparison.html from the measured files beside it:
static.json (static_metrics.py), contract-compare.json (contract_probe.py),
suite.json (official RealWorld hurl suite), querycount.json (SQL statements per
article-list request) and v2-parity-status.json (ds2 parity status of the v2 port)."""
import html
import json
import os

H = os.path.dirname(os.path.abspath(__file__))
L = lambda f: json.load(open(os.path.join(H, f)))
static, contract, suite, qc, parity = (L("static.json"), L("contract-compare.json"), L("suite.json"),
                                       L("querycount.json"), L("v2-parity-status.json"))
e = html.escape
SYS = [("v1", "v1 port"), ("v2", "v2 port"), ("ref", "1chz reference")]


def num(n):
    return f"{n:,}"


# --- static table
rows = []
def srow(label, f, cls=""):
    rows.append(f'<tr class="{cls}"><td>{label}</td>' + "".join(f'<td class="num">{f(static[k])}</td>' for k, _ in SYS) + "</tr>")
srow("Gradle modules", lambda s: len(s["modules"]) if s["modules"] != ["."] else 1)
srow("Main Java files", lambda s: num(s["main_files"]))
srow("Main Java lines", lambda s: num(s["main_lines"]))
srow("Test Java lines", lambda s: num(s["test_lines"]))
srow("Test methods", lambda s: num(s["test_methods"]))
rows.append('<tr class="sec"><td colspan="4">Rails mechanisms copied into Java (lower is better)</td></tr>')
for k in static["v1"]["rails"]:
    srow(e(k), lambda s, k=k: (f'<span class="code {"bad" if s["rails"][k] else "ok"}">{s["rails"][k]}</span>'))
srow("<b>Total</b>", lambda s: f'<b>{sum(s["rails"].values())}</b>', "total")
rows.append('<tr class="sec"><td colspan="4">Standard Spring building blocks used</td></tr>')
for k in static["v1"]["spring"]:
    srow(e(k), lambda s, k=k: (f'<span class="code {"ok" if s["spring"][k] else "dim0"}">{s["spring"][k]}</span>'))
srow("<b>Total</b>", lambda s: f'<b>{sum(s["spring"].values())}</b>', "total")
STATIC = "\n".join(rows)

# --- contract probe
summ = contract["summary"]
def bar(s):
    parts = []
    for k, cls in (("exact", "ok"), ("shape", "ok2"), ("status", "mid"), ("differs", "bad")):
        n = s.get(k, 0)
        if n:
            parts.append(f'<span class="seg {cls}" style="flex:{n}">{n}</span>')
    return '<div class="stack">' + "".join(parts) + "</div>"
crow = []
for r in contract["rows"]:
    def cell(v):
        st, verdict = v.split(" ", 1)
        return f'<td class="num"><span class="code {dict(exact="ok", shape="ok2", status="mid", differs="bad")[verdict]}">{st}</span></td>'
    crow.append(f'<tr><td>{e(r["step"])}</td><td class="mono small">{e(r["req"])}</td><td class="num"><span class="code base">{r["rails"]}</span></td>'
                f'{cell(r["v1"])}{cell(r["v2"])}{cell(r["ref1chz"])}</tr>')

# --- suite
srows = []
cols = ["rails", "v1", "v2", "ref", "ref_follow"]
for f in sorted(suite["rails"]):
    srows.append(f'<tr><td class="mono">{e(f)}.hurl</td>' + "".join(
        f'<td class="num">{suite[c][f][0]}<span class="dim"> / {suite[c][f][1]}</span>{" <span class=\"pill closed\">pass</span>" if suite[c][f][2] else ""}</td>' for c in cols) + "</tr>")
srows.append('<tr class="total"><td>Total assertions (passed / failed)</td>' + "".join(
    f'<td class="num">{sum(v[0] for v in suite[c].values())}<span class="dim"> / {sum(v[1] for v in suite[c].values())}</span></td>' for c in cols) + "</tr>")
srows.append('<tr class="total"><td>Files passing</td>' + "".join(
    f'<td class="num">{sum(1 for v in suite[c].values() if v[2])} of 13</td>' for c in cols) + "</tr>")

# --- parity
prow = []
R = C = 0
for c in sorted(parity["changes"], key=lambda c: (not c.get("bootstrap"), c["change"])):
    R += c["rules"]; C += c["covered"]
    state = "closed" if c["closed"] else "partial"
    prow.append(f'<tr><td class="mono">{e(c["change"][7:])}</td><td class="num">{c["rules"]}</td><td class="num">{c["covered"]}</td>'
                f'<td><span class="pill {state}">{"Closed on parity" if c["closed"] else "Rest proven by tests"}</span></td></tr>')

out = open(os.path.join(H, "report_template.html")).read()
for k, v in {
    "{{STATIC}}": STATIC, "{{BAR_V1}}": bar(summ["v1"]), "{{BAR_V2}}": bar(summ["v2"]), "{{BAR_REF}}": bar(summ["ref1chz"]),
    "{{CONTRACT_ROWS}}": "\n".join(crow), "{{SUITE_ROWS}}": "\n".join(srows), "{{PARITY_ROWS}}": "\n".join(prow),
    "{{PARITY_TOTAL}}": f"{C} of {R}", "{{Q_V1}}": str(qc["v1"]["statements"]), "{{Q_V2}}": str(qc["v2"]["statements"]),
    "{{V1_LINES}}": num(static["v1"]["main_lines"]), "{{V2_LINES}}": num(static["v2"]["main_lines"]),
    "{{REF_LINES}}": num(static["ref"]["main_lines"]),
    "{{V1_RAILS}}": str(sum(static["v1"]["rails"].values())), "{{V2_RAILS}}": str(sum(static["v2"]["rails"].values())),
    "{{V1_SPRING}}": str(sum(static["v1"]["spring"].values())), "{{V2_SPRING}}": str(sum(static["v2"]["spring"].values())),
    "{{REF_SPRING}}": str(sum(static["ref"]["spring"].values())),
}.items():
    out = out.replace(k, v)
open(os.path.join(H, "conduit-v2-comparison.html"), "w").write(out)
print("wrote", len(out), "bytes")
