#!/usr/bin/env python3
"""열린국회정보: 21·22대 본회의 표결 목록, 의견이 갈린 법안의 의원별 표결, 주제별 발의 법안. 키는 출력하지 않는다."""
import json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
KEY = os.environ.get("ASSEMBLY_KEY", "")
if not KEY: sys.exit("ASSEMBLY_KEY 비밀값이 없습니다.")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "nec"); os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def call(svc, **p):
    url = "https://open.assembly.go.kr/portal/openapi/" + svc + "?" + urllib.parse.urlencode({"KEY": KEY, "Type": "json", **p})
    for a in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r: return json.load(r)
        except Exception as e:
            print(f"{svc} 재시도 {a+1}: {type(e).__name__} {str(e)[:80].replace(KEY,'***')}", flush=True); time.sleep(min(60, 4 * 2 ** a))
    return {}
def rows(svc, size=1000, **p):
    out, page = [], 1
    while True:
        d = call(svc, pIndex=page, pSize=size, **p)
        if svc not in d:
            if (d.get("RESULT") or {}).get("CODE") != "INFO-200": print(svc, p, str(d.get("RESULT"))[:120], flush=True)
            break
        tot = d[svc][0]["head"][0]["list_total_count"]; out += d[svc][1].get("row", []) if len(d[svc]) > 1 else []
        if len(out) >= tot: break
        page += 1
    return out
def save(n, x):
    with open(os.path.join(OUT, n), "w", encoding="utf-8") as f: f.write("[\n" + ",\n".join(json.dumps(i, ensure_ascii=False, separators=(",", ":")) for i in x) + "\n]\n")
    print(n, len(x), flush=True)
KEEP = ["BILL_ID", "BILL_NO", "BILL_NAME", "PROC_DT", "PROC_RESULT_CD", "CURR_COMMITTEE", "AGE", "MEMBER_TCNT", "VOTE_TCNT", "YES_TCNT", "NO_TCNT", "BLANK_TCNT"]
picked = []
for age in ("20", "21", "22"):
    b = [{k: r.get(k) for k in KEEP} for r in rows("ncocpgfiaoituanbr", AGE=age)]
    save(f"plenary_{age}.json", b)
    law = [r for r in b if r["VOTE_TCNT"]]
    sc = lambda r: ((r["NO_TCNT"] or 0) + (r["BLANK_TCNT"] or 0)) / max(1, r["VOTE_TCNT"] or 1)
    key = [r for r in law if re.search("노동조합 및 노동관계조정법|기본소득|기본사회|국가보안법|민주유공자|민주화운동|중대재해|공정거래법|상법|양곡관리법|방송법|방송문화진흥회법|검찰|형사소송법|정부조직법|국민연금법|공직선거법", r["BILL_NAME"] or "")]
    s = {r["BILL_ID"]: r for r in key[:60] + sorted(law, key=sc, reverse=True)[:(40 if age == "20" else 110)]}
    picked += list(s.values())
def votes(b):
    rs = rows("nojepdqqaweusdfbi", AGE=b["AGE"], BILL_ID=b["BILL_ID"], size=400)
    C = {"찬성": "Y", "반대": "N", "기권": "B", "불참": "A"}
    return {"id": b["BILL_ID"], "no": b["BILL_NO"], "age": b["AGE"], "name": b["BILL_NAME"], "dt": b["PROC_DT"], "v": [[r.get("HG_NM"), r.get("MONA_CD"), r.get("POLY_NM"), C.get(r.get("RESULT_VOTE_MOD"), "?")] for r in rs]}
with ThreadPoolExecutor(3) as ex: V = list(ex.map(votes, picked))
save("votes_pick.json", V)
P = []
SVC = "nzmimeepazxkubdpn"
for nm in ("노동조합 및 노동관계조정법", "기본소득", "기본사회", "민주유공자", "국가보안법", "농어촌 기본", "청년기본소득"):
    for age in ("16", "17", "18", "19", "20", "21", "22"):
        for r in rows(SVC, AGE=age, BILL_NAME=nm):
            P.append({k: r.get(k) for k in ("BILL_NO", "BILL_NAME", "PROPOSE_DT", "PROC_RESULT", "PROC_DT", "AGE", "RST_PROPOSER", "PUBL_PROPOSER", "PROPOSER", "DETAIL_LINK")} | {"q": nm})
save("bills_topic.json", P)
