#!/usr/bin/env python3
"""열린국회정보 수집: 22대 의원 인적사항, 본회의 처리 법안 표결 집계, 법안별 의원 표결.
키는 환경변수 ASSEMBLY_KEY에서만 읽고, 어떤 출력·파일에도 남기지 않는다."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

KEY = os.environ.get("ASSEMBLY_KEY", "")
if not KEY:
    sys.exit("ASSEMBLY_KEY 비밀값이 없습니다.")
BASE = "https://open.assembly.go.kr/portal/openapi/"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "assembly")
os.makedirs(OUT, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/json,text/plain,*/*"}

def call(svc, use_key=True, **params):
    q = {"Type": "json", **params}
    if use_key:
        q = {"KEY": KEY, **q}
    url = BASE + svc + "?" + urllib.parse.urlencode(q)
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except Exception as e:  # 키가 들어간 주소는 출력하지 않는다
            info = ""
            if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError):
                info = f" {type(e.reason).__name__} {str(e.reason)[:120]}"
            if isinstance(e, urllib.error.HTTPError):
                body = e.read()[:300].decode("utf-8", "replace").replace(KEY, "***")
                info = f" HTTP {e.code} {body!r}"
            print(f"{svc} 재시도 {attempt + 1}: {type(e).__name__}{info}", flush=True)
            time.sleep(min(90, 5 * 2 ** attempt))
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
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{name}: {len(data)}건", flush=True)

if os.environ.get("MODE", "full") == "test":
    print(f"키 길이 {len(KEY)}자", flush=True)
    try:
        d = call("nwvrqwxyaytdsfvhu", use_key=False, pIndex=1, pSize=5)
        print("키 없이 호출: 서버 응답", list(d)[:2], flush=True)
    except SystemExit as e:
        print("키 없이 호출도 실패:", e, flush=True)
    m = rows("nwvrqwxyaytdsfvhu", size=5, limit=5)
    b = rows("ncocpgfiaoituanbr", size=5, limit=5, AGE="22")
    v = rows("nojepdqqaweusdfbi", size=5, limit=5, AGE="22", BILL_ID=b[0]["BILL_ID"]) if b else []
    save("test_members.json", m); save("test_bills.json", b); save("test_votes.json", v)
    sys.exit(0)

members = rows("nwvrqwxyaytdsfvhu")                     # 국회의원 인적사항(현직)
save("members_22.json", members)
bills = rows("ncocpgfiaoituanbr", AGE="22")             # 본회의 처리 의안 표결 집계
save("plenary_bills_22.json", bills)
# 법안별 의원 표결: 용량을 줄이려 "MONA_CD|POLY_CD|결과" 한 줄씩 저장
CODE = {"찬성": "Y", "반대": "N", "기권": "B", "불참": "A"}
votes, people, parties, fail = {}, {}, {}, []
for i, b in enumerate(bills):
    if not b.get("BILL_ID"):
        continue
    try:
        rs = rows("nojepdqqaweusdfbi", AGE="22", BILL_ID=b["BILL_ID"])
    except SystemExit as e:
        fail.append([b.get("BILL_NO"), str(e)])
        rs = []
    votes[b["BILL_ID"]] = [f'{r.get("MONA_CD")}|{r.get("POLY_CD")}|{CODE.get(r.get("RESULT_VOTE_MOD"), r.get("RESULT_VOTE_MOD"))}' for r in rs]
    for r in rs:
        people[r.get("MONA_CD")] = [r.get("HG_NM"), r.get("HJ_NM"), r.get("ORIG_NM")]
        parties[r.get("POLY_CD")] = r.get("POLY_NM")
    if i % 100 == 0:
        print(f"의원 표결 {i}/{len(bills)}", flush=True)
    time.sleep(0.15)
save("member_votes_22.json", votes)
save("vote_people_22.json", people)
save("vote_parties_22.json", parties)
save("vote_failures_22.json", fail)
