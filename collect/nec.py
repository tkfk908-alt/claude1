#!/usr/bin/env python3
"""선관위 당선인·후보자 정보(공공데이터포털) 수집.
키는 환경변수에서만 읽고 출력·파일에 남기지 않는다. 주소(addr)와 생일의 월일은 저장하지 않는다."""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

ENV = ["NEC_API_KEY", "NEC_API_KEY2"]
KEYS = {}
for n in ENV:
    v = os.environ.get(n, "").strip()
    if v:
        KEYS[n] = urllib.parse.unquote(v) if "%" in v else v
if not KEYS:
    sys.exit("선관위 키 비밀값이 없습니다.")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "nec")
os.makedirs(OUT, exist_ok=True)
B = "https://apis.data.go.kr/9760000/"
WIN = "WinnerInfoInqireService2/getWinnerInfoInqire"
CAN = "PofelcddInfoInqireService/getPofelcddRegistSttusInfoInqire"
CODE = "CommonCodeService/getCommonSgCodeList"
KEEP = ["sgId", "sgTypecode", "huboid", "sggName", "sdName", "wiwName", "giho", "status", "jdName", "name", "hanjaName",
        "gender", "age", "job", "edu", "career1", "career2", "dugsu", "dugyul"]

def scrub(s):
    for k in KEYS.values():
        for f in (k, urllib.parse.quote(k, safe=""), urllib.parse.quote_plus(k)):
            s = s.replace(f, "***")
    return s

def parse(raw):
    t = raw.decode("utf-8", "replace").strip()
    if t.startswith("{"):
        d = json.loads(t).get("response", {})
        h, b = d.get("header", {}), d.get("body") or {}
        it = (b.get("items") or {})
        it = it.get("item", []) if isinstance(it, dict) else it
        return str(h.get("resultCode")), h.get("resultMsg"), int(b.get("totalCount") or 0), it if isinstance(it, list) else [it]
    r = ET.fromstring(t)
    g = lambda x: (r.findtext(".//" + x) or "").strip()
    code = g("resultCode") or g("returnReasonCode") or "?"
    msg = g("resultMsg") or g("returnAuthMsg") or g("errMsg")
    return code, msg, int(g("totalCount") or 0), [{c.tag: (c.text or "").strip() for c in i} for i in r.iter("item")]

def call(key, path, **p):
    url = B + path + "?" + urllib.parse.urlencode({"ServiceKey": key, "resultType": "json", **p})
    last = ""
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
                return parse(r.read())
        except urllib.error.HTTPError as e:
            body = e.read()
            try:
                c = parse(body)
                return c
            except Exception:
                last = f"HTTP {e.code} " + scrub(body[:200].decode("utf-8", "replace"))
                if e.code in (401, 403):
                    return str(e.code), last, 0, []
        except Exception as e:
            last = scrub(f"{type(e).__name__} {str(e)[:120]}")
        time.sleep(min(60, 4 * 2 ** a))
    return "ERR", last, 0, []

good = {}
print("== 키 시험", flush=True)
for svc, path in (("당선인", WIN), ("후보자", CAN), ("코드", CODE)):
    for n, k in KEYS.items():
        p = dict(pageNo=1, numOfRows=3)
        if svc != "코드":
            p.update(sgId="20240410", sgTypecode="2")
        c, m, t, it = call(k, path, **p)
        print(f"{svc} / {n}: code={c} msg={m} total={t} rows={len(it)}", flush=True)
        if it and svc not in good:
            good[svc] = k
log = {"works": {s: next(n for n, k in KEYS.items() if k == v) for s, v in good.items()}, "sets": []}

def rows(svc, path, sid, typ):
    get = lambda pg: call(good[svc], path, pageNo=pg, numOfRows=100, sgId=sid, sgTypecode=typ)
    code, msg, tot, out = get(1)
    if tot > len(out) and out:
        with ThreadPoolExecutor(5) as ex:
            for c, m, t, it in ex.map(get, range(2, (tot + 99) // 100 + 1)):
                out += it
    slim = []
    for r in out:
        s = {k: r[k] for k in KEEP if r.get(k) not in (None, "")}
        s["birthYear"] = re.sub(r"\D", "", str(r.get("birthday") or ""))[:4]
        slim.append(s)
    log["sets"].append([svc, sid, typ, tot, len(slim), code, msg])
    print(f"{svc} {sid} 유형{typ}: {len(slim)}/{tot} {code}", flush=True)
    return slim

def save(name, data):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in data) + "\n]\n" if isinstance(data, list) else json.dumps(data, ensure_ascii=False, indent=1))

if "코드" in good:
    codes, page = [], 1
    while True:
        c, m, t, it = call(good["코드"], CODE, pageNo=page, numOfRows=100)
        codes += it
        if not it or len(codes) >= t:
            break
        page += 1
    save("codes.json", codes)

GEN = ["19880426", "19920324", "19960411", "20000413", "20040415", "20080409", "20120411", "20160413", "20200415", "20240410"]
BYE = ["20101027", "20110427", "20111026", "20121219", "20130424", "20131030", "20140730", "20150429", "20151028", "20170412", "20180613",
       "20190403", "20210407", "20220309", "20220601", "20230405", "20231011", "20241016", "20250402", "20260603"]
PRE = ["19871216", "19921218", "19971218", "20021219", "20071219", "20121219", "20170509", "20220309", "20250603"]
LOC = ["19950627", "19980604", "20020613", "20060531", "20100602", "20140604", "20180613", "20220601", "20260603"]
PLAN = {"assembly": [(d, t) for d in GEN for t in ("2", "7")], "assembly_by": [(d, "2") for d in BYE],
        "president": [(d, "1") for d in PRE], "governor": [(d, "3") for d in LOC], "mayor": [(d, "4") for d in LOC]}
ONLY = os.environ.get("ONLY", "")
for svc, path, tag in (("당선인", WIN, "win"), ("후보자", CAN, "can")):
    if svc not in good:
        continue
    for grp, lst in PLAN.items():
        if ONLY and f"{tag}_{grp}" != ONLY:
            continue
        data = []
        for d, t in lst:
            data += rows(svc, path, d, t)
        save(f"{tag}_{grp}.json", data)
save(f"log_{ONLY or 'all'}.json", log)
