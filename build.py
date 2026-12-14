"""data/{grid,posts,inpock}_<날짜>.json → board.json (보드 index.html이 읽는다). python3 build.py 2026-12-14 [/Volumes/T7/하우제로]
grid = Aside u1 instagram.com/howzero__/reels/ (hypeduck 확장 표시), posts = fetch_posts.py(오픈퍼널 get_post 캡션·댓글), inpock = Aside 인포크 매니저(howzero)."""
import datetime as dt, difflib, glob, json, os, re, statistics, sys
day = sys.argv[1]; REPO = sys.argv[2] if len(sys.argv) > 2 else "/Volumes/T7/하우제로"
D = lambda k: json.load(open(f"data/{k}_{day}.json"))
grid, posts, ip = D("grid"), D("posts"), D("inpock")

def num(s): return int(s.replace(",", ""))
def norm(s): return re.sub(r"[\s·.,!?'\"‘’“”()]", "", s or "")

# 회차 번호: 레포 NN_caption.txt 첫 문장과 맞춘다
eps = []
for f in glob.glob(f"{REPO}/12-ig-reels/*/*_caption.txt"):
    eps.append((os.path.basename(os.path.dirname(f)).split("-")[0], norm(open(f).read()[:60]), open(f).read().split("\n")[0]))

# 인포크 자동화: 캡션 앞부분 → 전송·클릭 합계
autos = []
for a in ip["arts"]:
    m = re.findall(r"전송\s*([\d,]+)\s*클릭\s*([\d,]+)", a)
    autos.append((norm(a[:40]), sum(num(x) for x, _ in m), sum(num(y) for _, y in m)))

reels = []
for href, g in grid.items():
    code = href.rstrip("/").split("/")[-1]
    p = posts[code]
    head = re.search(r"조회 ([\d,]+) · 좋아요 [\d,]+ · 댓글 ([\d,]+) .*? · (\d{4}-\d\d-\d\d)", p)
    cap = p.split("\n")[2].strip() if "\n" in p else ""
    gv = re.match(r"([\d.,]+)(k?)", g)
    views = round(float(gv.group(1).replace(",", "")) * (1000 if gv.group(2) else 1))  # 그리드 숫자(인스타 표시값)가 최신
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
    reels.append(dict(code=code, posted=posted, title=title, cap=cap[:160], views=views, comments=comments,
                      pinned="Pinned" in g, restricted=restricted, ep=epno, dm_sent=au[1] if au else None, dm_click=au[2] if au else None))
reels.sort(key=lambda r: r["posted"], reverse=True)

med = statistics.median(r["views"] for r in reels)
for r in reels:
    r["idx"] = round(r["views"] / med, 2)
    r["crate"] = round(r["comments"] / r["views"] * 100, 2) if r["views"] else None

d0 = dt.date.fromisoformat(day); mon = d0 - dt.timedelta(days=d0.weekday())
weeks = []
for k in range(6):  # 최근 6주 게시 기준 묶음
    s = mon - dt.timedelta(days=7 * (k + 1)); e = s + dt.timedelta(days=6)
    rs = [r for r in reels if s.isoformat() <= r["posted"] <= e.isoformat()]
    weeks.append(dict(start=s.isoformat(), end=e.isoformat(), label=f"{s:%m/%d}~{e:%m/%d}", n=len(rs),
                      views=sum(r["views"] for r in rs), med_idx=round(statistics.median(r["idx"] for r in rs), 2) if rs else None,
                      hits=sum(r["idx"] >= 2 for r in rs), comments=sum(r["comments"] for r in rs)))
mm = re.search(r"보낸 DM\s*([\d,]+)[\s\S]*?읽음\s*([\d,]+)[\s\S]*?클릭\s*([\d,]+)[\s\S]*?주간\s*([\d,]+)", ip["main"])
board = dict(day=day, median=med, total=len(reels), followers=json.load(open(f"data/account_{day}.json"))["followers"] if os.path.exists(f"data/account_{day}.json") else None,
             inpock=dict(sent=num(mm.group(1)), read=num(mm.group(2)), click=num(mm.group(3)), week_sent=num(mm.group(4)), autos=len(ip["arts"])),
             weeks=weeks, reels=reels)
# 셀프체크
assert len(reels) == len(grid) and all(r["views"] > 0 for r in reels), "조회 파싱 실패"
assert weeks[0]["n"] >= 1, "지난주 릴스 없음?"
json.dump(board, open("board.json", "w"), ensure_ascii=False, indent=1)
print("median", med, "| last week", weeks[0], "| ep matched", sum(1 for r in reels if r["ep"]), "| dm matched", sum(1 for r in reels if r["dm_sent"] is not None))
for r in reels[:12]: print(r["posted"], r["ep"], r["views"], r["idx"], r["comments"], r["dm_sent"], r["dm_click"], r["title"][:40])
