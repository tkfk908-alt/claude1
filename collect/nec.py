#!/usr/bin/env python3
"""중앙선거관리위원회 공공데이터(data.go.kr) 확인용 수집.
키는 환경변수 NEC_API_KEY에서만 읽고, 어떤 출력·파일에도 남기지 않는다(응답 본문에 섞여 와도 ***로 가린다)."""
import json, os, re, time, urllib.error, urllib.parse, urllib.request

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "nec")
os.makedirs(OUT, exist_ok=True)
RAW = os.environ.get("NEC_API_KEY", "").strip()
KEY = urllib.parse.unquote(RAW) if "%" in RAW else RAW   # 인코딩된 키가 들어 있어도 한 번만 인코딩되게
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0", "Accept": "application/json,*/*"}
BASE = "https://apis.data.go.kr/9760000/"
status = {"checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "key": "present" if KEY else "missing", "endpoints": {}}

def red(s):
    for k in {KEY, RAW, urllib.parse.quote(KEY, safe="")}:
        if k: s = s.replace(k, "***")
    return s

def save(name, data):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{name} 저장", flush=True)

def call(path, **params):
    q = urllib.parse.urlencode({"serviceKey": KEY, "resultType": "json", **params})
    url = BASE + path + "?" + q
    last = ""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                raw = r.read().decode("utf-8", "replace")
            try:
                d = json.loads(raw)
            except json.JSONDecodeError:   # 키 오류는 XML로 오는 경우가 많다
                m = re.search(r"<returnAuthMsg>(.*?)</returnAuthMsg>|<resultMsg>(.*?)</resultMsg>", raw)
                return {"_error": red(next(g for g in m.groups() if g) if m else raw[:200])}
            return d
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {red(e.read()[:200].decode('utf-8', 'replace'))}"
            if e.code in (401, 403):
                return {"_error": last}
        except Exception as e:
            last = f"{type(e).__name__} {red(str(e))[:150]}"
        print(f"{path} 재시도 {attempt + 1}: {last}", flush=True)
        time.sleep(5 * 2 ** attempt)
    return {"_error": last}

def items(path, **params):
    out, page = [], 1
    while True:
        d = call(path, pageNo=page, numOfRows=100, **params)
        if "_error" in d:
            status["endpoints"][path] = d["_error"]; return None
        body = d.get("response", {}).get("body") or d.get("getCommonSgCodeList", {})
        head = d.get("response", {}).get("header", {})
        code = head.get("resultCode", "")
        if code and code not in ("INFO-00", "00"):
            status["endpoints"][path] = f"{code} {head.get('resultMsg', '')}"
            return [] if code in ("INFO-03", "03") else None   # 03 = 자료 없음
        it = (body.get("items") or {}).get("item", []) if isinstance(body.get("items"), dict) else body.get("items", [])
        if isinstance(it, dict): it = [it]
        out += it
        total = int(body.get("totalCount", len(out)) or 0)
        status["endpoints"][path] = "ok"
        if len(out) >= total or not it: return out
        page += 1

if not KEY:
    save("status.json", status); raise SystemExit(0)

# 1) 선거 코드 목록
codes = items("CommonCodeService/getCommonSgCodeList")
if codes is not None:
    save("sg_codes.json", [{k: c.get(k) for k in ("sgId", "sgName", "sgTypecode", "sgVotedate")} for c in codes])

# 2) 비례대표 당선인(2020·2024): 정당별 의석
W = "WinnerInfoInqireService2/getWinnerInfoInqire"
pr = {}
for sg in ("20200415", "20240410"):
    w = items(W, sgId=sg, sgTypecode="7")
    if w is None: break
    by = {}
    for x in w: by[x.get("jdName")] = by.get(x.get("jdName"), 0) + 1
    pr[sg] = {"total": len(w), "by_party": dict(sorted(by.items(), key=lambda t: -t[1]))}
if pr: save("pr_seats.json", pr)

# 3) 2026년 재·보궐 국회의원 당선인 (지역구 sgTypecode 2). 코드 목록 승인이 없으면 6월 3일 선거일로 직접 묻는다
if not codes:
    codes = [{"sgId": "20260603", "sgTypecode": "2", "sgName": "2026.6.3 (코드 목록 없이 직접 조회)"}]
if codes:
    byelec = {}
    for c in codes:
        if str(c.get("sgId", "")).startswith("2026") and str(c.get("sgTypecode")) == "2":
            w = items(W, sgId=c["sgId"], sgTypecode="2")
            if w:
                byelec[c["sgId"]] = {"sgName": c.get("sgName"), "winners": [{k: x.get(k) for k in ("sdName", "sggName", "jdName", "name")} for x in w]}
    save("byelections_2026.json", byelec)

save("status.json", status)
