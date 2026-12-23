#!/usr/bin/env python3
"""열린국회정보 수집: 22대 의원 인적사항, 본회의 처리 법안 표결 집계, 법안별 의원 표결.
키는 환경변수 ASSEMBLY_KEY에서만 읽고, 어떤 출력·파일에도 남기지 않는다."""
import json, os, sys, time, urllib.parse, urllib.request

KEY = os.environ.get("ASSEMBLY_KEY", "")
if not KEY:
    sys.exit("ASSEMBLY_KEY 비밀값이 없습니다.")
BASE = "https://open.assembly.go.kr/portal/openapi/"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "assembly")
os.makedirs(OUT, exist_ok=True)

def call(svc, **params):
    q = {"KEY": KEY, "Type": "json", **params}
    url = BASE + svc + "?" + urllib.parse.urlencode(q)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # 키가 들어간 주소는 출력하지 않는다
            print(f"{svc} 재시도 {attempt + 1}: {type(e).__name__}", flush=True)
            time.sleep(3 * (attempt + 1))
    raise SystemExit(f"{svc} 호출 실패")

def rows(svc, size=1000, limit=None, **params):
    out, page = [], 1
    while True:
        d = call(svc, pIndex=page, pSize=size, **params)
        if svc not in d:
            res = d.get("RESULT", {})
            code = res.get("CODE", "?")
            if code == "INFO-200":
                break
            raise SystemExit(f"{svc} 응답 오류 {code} {res.get('MESSAGE', '')}")
        head, body = d[svc][0]["head"], d[svc]
        total = head[0]["list_total_count"]
        out += body[1].get("row", []) if len(body) > 1 else []
        print(f"{svc}: {len(out)}/{total}", flush=True)
        if len(out) >= total or (limit and len(out) >= limit):
            break
        page += 1
    return out

def save(name, data):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
    print(f"{name}: {len(data)}건", flush=True)

if os.environ.get("MODE", "full") == "test":
    m = rows("nwvrqwxyaytdsfvhu", size=5, limit=5)
    b = rows("ncocpgfiaoituanbr", size=5, limit=5, AGE="22")
    v = rows("nojepdqqaweusdfbi", size=5, limit=5, AGE="22", BILL_ID=b[0]["BILL_ID"]) if b else []
    save("test_members.json", m); save("test_bills.json", b); save("test_votes.json", v)
    sys.exit(0)

members = rows("nwvrqwxyaytdsfvhu")                     # 국회의원 인적사항(현직)
save("members_22.json", members)
bills = rows("ncocpgfiaoituanbr", AGE="22")             # 본회의 처리 의안 표결 집계
save("plenary_bills_22.json", bills)
votes = {}
for i, b in enumerate(bills):
    if not b.get("BILL_ID"):
        continue
    try:
        votes[b["BILL_ID"]] = rows("nojepdqqaweusdfbi", AGE="22", BILL_ID=b["BILL_ID"])
    except SystemExit as e:
        print(f"{b.get('BILL_NO')} 의원 표결 없음: {e}", flush=True)
    if i % 100 == 0:
        print(f"의원 표결 {i}/{len(bills)}", flush=True)
    time.sleep(0.2)
save("member_votes_22.json", votes)
