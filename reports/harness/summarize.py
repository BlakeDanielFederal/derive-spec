import json,sys,glob,os
# per file: requests executed, asserts passed/failed (from hurl --report-json)
root=sys.argv[1]; tot=[0,0,0]
for d in sorted(glob.glob(f"{root}/json-*")):
    r=json.load(open(f"{d}/report.json"))
    for f in r:
        ent=f.get("entries",[]); ok=bad=0
        for e in ent:
            for a in e.get("asserts",[]):
                if a.get("success"): ok+=1
                else: bad+=1
            for c in e.get("captures",[]): pass
        tot[0]+=len(ent); tot[1]+=ok; tot[2]+=bad
        print(f"{os.path.basename(d)[5:]:22} requests={len(ent):3} asserts ok={ok:4} fail={bad:4} {'PASS' if f.get('success') else 'FAIL'}")
print(f"TOTAL requests={tot[0]} asserts ok={tot[1]} fail={tot[2]}  ({100*tot[1]/max(1,tot[1]+tot[2]):.1f}% pass)")
