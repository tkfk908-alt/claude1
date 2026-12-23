#!/usr/bin/env python3
"""열린국회정보 '국회의원 정보 통합'(역대 의원) 수집. 보좌진 이름·전화·이메일은 저장하지 않는다."""
import json, os, re, sys, time, urllib.parse, urllib.request
KEY = os.environ.get("ASSEMBLY_KEY", "")
if not KEY:
    sys.exit("ASSEMBLY_KEY 비밀값이 없습니다.")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "nec"); os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
S = "ALLNAMEMBER"
def call(page):
    url = "https://open.assembly.go.kr/portal/openapi/" + S + "?" + urllib.parse.urlencode({"KEY": KEY, "Type": "json", "pIndex": page, "pSize": 300})
    for a in range(9):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print(f"재시도 {a+1}: {type(e).__name__} {str(e)[:80].replace(KEY,'***')}", flush=True); time.sleep(min(90, 5 * 2 ** a))
    sys.exit("호출 실패")
out, page = [], 1
KEEP = ["NAAS_CD", "NAAS_NM", "NAAS_CH_NM", "PLPT_NM", "ELECD_NM", "GTELT_ERACO", "NTR_DIV", "RLCT_DIV_NM", "BRF_HST"]
while True:
    d = call(page)
    if S not in d:
        print("응답:", str(d.get("RESULT"))[:200]); break
    tot = d[S][0]["head"][0]["list_total_count"]; rs = d[S][1].get("row", [])
    if page == 1 and rs: print("항목:", sorted(rs[0]))
    for r in rs:
        s = {k: r.get(k) for k in KEEP if r.get(k)}; s["birthYear"] = re.sub(r"\D", "", str(r.get("BIRDY_DT") or ""))[:4]; out.append(s)
    print(f"{len(out)}/{tot}", flush=True)
    if not rs or len(out) >= tot: break
    page += 1
with open(os.path.join(OUT, "members_all.json"), "w", encoding="utf-8") as f:
    f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out) + "\n]\n")
