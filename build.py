"""data/{grid,posts,inpock}_<날짜>.json → board.json (보드 index.html이 읽는다). python3 build.py 2026-12-14 [/Volumes/T7/하우제로]
grid = Aside u1 instagram.com/howzero__/reels/ (hypeduck 확장 표시), posts = fetch_posts.py(오픈퍼널 get_post 캡션·댓글), inpock = Aside 인포크 매니저(howzero)."""
import datetime as dt, difflib, glob, json, os, re, statistics, sys
day = sys.argv[1]; REPO = sys.argv[2] if len(sys.argv) > 2 else "/Volumes/T7/하우제로"
D = lambda k: json.load(open(f"data/{k}_{day}.json"))
grid, posts, ip = D("grid"), D("posts"), D("inpock")

def num(s): return int(s.replace(",", ""))
def norm(s): return re.sub(r"[\s·.,!?'\"‘’“”()]", "", s or "")

# 회차 번호: 레포 NN_caption.txt 첫 문장과 맞춘다. launchd는 T7을 못 읽어서 읽힐 때 data/eps.json에 복사해 둔다
eps = []
for f in glob.glob(f"{REPO}/12-ig-reels/*/*_caption.txt"):
    t = open(f).read()
    eps.append((os.path.basename(os.path.dirname(f)).split("-")[0], norm(t[:60]), t.split("\n")[0]))
if eps:
    json.dump(eps, open("data/eps.json", "w"), ensure_ascii=False)
elif os.path.exists("data/eps.json"):
    eps = [tuple(e) for e in json.load(open("data/eps.json"))]

# 인포크 자동화: 캡션 앞부분 → 전송·클릭 합계
autos = []
for a in ip["arts"]:
    m = re.findall(r"전송\s*([\d,]+)\s*클릭\s*([\d,]+)", a)
    autos.append((norm(a[:40]), sum(num(x) for x, _ in m), sum(num(y) for _, y in m)))

def gview(g):
    m = re.match(r"([\d.,]+)(k?)", g)
    return round(float(m.group(1).replace(",", "")) * (1000 if m.group(2) else 1))

# 지난 측정과 비교: day 5일 전 이전의 가장 최근 그리드 스냅샷
prevs = sorted(p for p in glob.glob("data/grid_*.json") if p[10:20] <= (dt.date.fromisoformat(day) - dt.timedelta(days=5)).isoformat())
prev = {h.rstrip("/").split("/")[-1]: gview(v) for h, v in json.load(open(prevs[-1])).items()} if prevs else {}
prev_day = prevs[-1][10:20] if prevs else None

# 첫 문장 특징(자동 태그). 터짐 비교표에 쓴다
TAGS = [("limit", "클로드가 틀리거나 못 하는 순간", r"믿으면|못 ?봅니다|못 봐|틀리|틀려"),
        ("everyone", "누구나 하는 일이 주인공(엑셀·정산·보고서·블로그·메일·회의·와이파이·세팅)", r"엑셀|정산|보고서|블로그|메일|회의|와이파이|세팅|견적"),
        ("money", "돈·시간 손해를 짚음", r"손해|결제|값|돈|비용|시간|아깝|월급|외주비"),
        ("ban", "금지형(~마세요·그만)", r"마세요|그만|말고"),
        ("outsourcing", "외주·직원 비용 훅", r"외주|직원"),
        ("narrow", "좁은 주인공(유튜브·홈페이지·쇼츠·맥북·맛집·영상 편집·앱)", r"유튜브|홈페이지|쇼츠|맥북|맛집|영상 편집|앱 하나|회사 앱"),
        ("tool", "첫 문장에 영어 도구 이름", r"(?!Claude\b|AI\b|DM\b)\b[A-Za-z][A-Za-z-]{2,}"),
        ("kwcta", "키워드 CTA(댓글에 ‘○○’)", None)]

reels = []
for href, g in grid.items():
    code = href.rstrip("/").split("/")[-1]
    p = posts[code]
    head = re.search(r"조회 ([\d,]+) · 좋아요 [\d,]+ · 댓글 ([\d,]+) .*? · (\d{4}-\d\d-\d\d)", p)
    cap = p.split("\n")[2].strip() if "\n" in p else ""
    gv = re.match(r"([\d.,]+)(k?)", g)
    views = gview(g)  # 그리드 숫자(인스타 표시값)가 최신
    if gv.group(2) and head and abs(num(head.group(1)) - views) < 500:
        views = num(head.group(1))  # 'k' 반올림 대신 같은 범위의 정확한 값
    cm = re.search(r"댓글 ([\d,]+)", g)
    comments = num(cm.group(1)) if cm else (num(head.group(2)) if head else 0)
    date = re.search(r"게시 (\d{4})\.(\d+)\.(\d+)", g)
    posted = dt.date(*map(int, date.groups())).isoformat() if date else (head.group(3) if head else "")
    ov = json.load(open("data/override.json")).get(code)  # shortcut: get_post가 못 읽는 편(연령 제한 등)만 손으로 회차 지정
    restricted = "not publicly viewable" in p
    if ov and not cap: cap = next((e[2] for e in eps if e[0] == ov), "")
    title = re.split(r"(?<=[.?!요다])\s", cap, 1)[0]
    nc = norm(cap)
    ep = max(eps, key=lambda e: difflib.SequenceMatcher(None, e[1][:30], nc[:30]).ratio(), default=None)
    epno = ov or ep[0] if ep and difflib.SequenceMatcher(None, ep[1][:30], nc[:30]).ratio() > 0.7 else None
    au = next((a for a in autos if a[0][:18] and nc.startswith(a[0][:18])), None)
    tags = [k for k, _, rx in TAGS if rx and re.search(rx, title)] + (["kwcta"] if re.search(r"댓글에 ['‘]", cap) else [])
    reels.append(dict(code=code, tags=tags, gain=views - prev[code] if code in prev else None, posted=posted, title=title, cap=cap[:160], views=views, comments=comments,
                      pinned="Pinned" in g, restricted=restricted, ep=epno, dm_sent=au[1] if au else None, dm_click=au[2] if au else None))
reels.sort(key=lambda r: r["posted"], reverse=True)

med = statistics.median(r["views"] for r in reels)
for r in reels:
    r["idx"] = round(r["views"] / med, 2)
    r["crate"] = round(r["comments"] / r["views"] * 100, 2) if r["views"] else None

why = json.load(open("why.json")) if os.path.exists("why.json") else {}
for r in reels:
    if r["code"] in why: r["why"] = why[r["code"]]
tagstats = []
for k, label, _ in TAGS:
    on = [r for r in reels if k in r["tags"]]; off = [r for r in reels if k not in r["tags"]]
    if not on: continue
    tagstats.append(dict(key=k, label=label, n=len(on), hits=sum(r["idx"] >= 2 for r in on),
                         med=round(statistics.median(r["idx"] for r in on), 2), med_off=round(statistics.median(r["idx"] for r in off), 2) if off else None,
                         best=max(on, key=lambda r: r["idx"])["title"][:30]))
tagstats.sort(key=lambda t: -t["med"])

d0 = dt.date.fromisoformat(day); mon = d0 - dt.timedelta(days=d0.weekday())
weeks = []
for k in range(6):  # 최근 6주 게시 기준 묶음
    s = mon - dt.timedelta(days=7 * (k + 1)); e = s + dt.timedelta(days=6)
    rs = [r for r in reels if s.isoformat() <= r["posted"] <= e.isoformat()]
    weeks.append(dict(start=s.isoformat(), end=e.isoformat(), label=f"{s:%m/%d}~{e:%m/%d}", n=len(rs),
                      views=sum(r["views"] for r in rs), med_idx=round(statistics.median(r["idx"] for r in rs), 2) if rs else None,
                      hits=sum(r["idx"] >= 2 for r in rs), comments=sum(r["comments"] for r in rs)))
mm = re.search(r"보낸 DM\s*([\d.,]+만?)[\s\S]*?읽음\s*([\d.,]+만?)[\s\S]*?클릭\s*([\d.,]+만?)[\s\S]*?주간\s*([\d.,]+만?)", ip["main"])
kn = lambda t: round(float(t[:-1].replace(",", "")) * 10000) if t.endswith("만") else num(t)  # 인포크는 1만 넘으면 '1.9만'으로 줄여 보여 준다
assert kn("1.9만") == 19000 and kn("6,504") == 6504
board = dict(day=day, median=med, total=len(reels), followers=json.load(open(f"data/account_{day}.json"))["followers"] if os.path.exists(f"data/account_{day}.json") else None,
             inpock=dict(sent=kn(mm.group(1)), read=kn(mm.group(2)), click=kn(mm.group(3)), week_sent=kn(mm.group(4)), approx=[k for k, g in zip(("sent", "read", "click", "week_sent"), mm.groups()) if g.endswith("만")], autos=len(ip["arts"])),
             weeks=weeks, reels=reels, prev_day=prev_day, tags=tagstats, tag_labels={k: l for k, l, _ in TAGS}, summary=why.get("_summary"))
# 셀프체크
assert len(reels) == len(grid) and all(r["views"] > 0 for r in reels), "조회 파싱 실패"
assert weeks[0]["n"] >= 1, "지난주 릴스 없음?"
json.dump(board, open("board.json", "w"), ensure_ascii=False, indent=1)
print("median", med, "| last week", weeks[0], "| ep matched", sum(1 for r in reels if r["ep"]), "| dm matched", sum(1 for r in reels if r["dm_sent"] is not None))
for t in tagstats: print(t)
assert all(r.get("why") for r in reels if r["idx"] >= 2 and r["posted"] < "2026-12-14"), "해설 빠진 터진 편"  # 셀프체크: 지금 터진 편은 전부 해설 있음

