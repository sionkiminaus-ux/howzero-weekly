"""하우제로 주간보드 자동 갱신. launchd(ai.howzero.weekly-board, 월 10:10)가 부른다.
1) Aside u1: 인스타 @howzero__ 릴스 탭(hypeduck 표시값) → data/grid_<날짜>.json · account_<날짜>.json
2) Aside u1: 인포크 매니저(howzero) 자동화별 전송·클릭 → data/inpock_<날짜>.json (다른 계정이면 바꿔 읽고 되돌림)
3) fetch_posts.py(오픈퍼널 첫 문장) → build.py → board.json push → 맥 알림
사용: python3 weekly.py [--no-push]
"""
import base64, datetime as dt, json, subprocess, sys, traceback
from pathlib import Path

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))

GRID_JS = r"""
const tl=(await listBrowserTabs()).filter(t=>/instagram\.com/.test(t.url));
if (tl.length) await attachBrowserTab(tl[0].targetId); else await openTab('https://www.instagram.com/howzero__/reels/');
await page.goto('https://www.instagram.com/howzero__/reels/'); await page.waitForTimeout(4000);
const btn=page.getByRole('button',{name:/불러오기/}).first();
if (await btn.count()) { await btn.click(); }
let loaded=0; for(let i=0;i<30;i++){ const t=(await page.locator('main').innerText()); const m=t.match(/(\d+)\s*개\s*·\s*다시 불러오기/); if(m){loaded=+m[1];break;} await page.waitForTimeout(2000); }
const got={};
for(let i=0;i<20;i++){ for(const a of await page.locator('main a[href*="/reel/"]').all()){ got[await a.getAttribute('href')]=(await a.innerText()).replace(/\s+/g,' '); } await page.mouse.wheel(0,2500); await page.waitForTimeout(1200); }
const body=await page.locator('main').innerText();
const fol=(body.match(/([\d,]+)\s*followers/)||body.match(/팔로워\s*([\d,]+)/)||[])[1];
const posts=(body.match(/([\d,]+)\s*posts/)||body.match(/게시물\s*([\d,]+)/)||[])[1];
console.log('RESULT:'+Buffer.from(JSON.stringify({loaded, grid:got, followers:fol, posts})).toString('base64'));
"""

INPOCK_JS = r"""
const want='howzero';
const tl=(await listBrowserTabs()).filter(t=>/link\.inpock\.co\.kr\/admin/.test(t.url));
let att=false; if (tl.length) { try { await attachBrowserTab(tl[0].targetId); att=true; } catch(e) {} }
if (!att) await openTab('https://link.inpock.co.kr/admin/manager');
const acctOf=async()=>((await page.locator('body').innerText()).match(/(\S+)\s+매니저 플랜/)||[])[1];
const sw=async(name)=>{ await page.goto('https://link.inpock.co.kr/admin/menu'); await page.locator('main button').first().click(); const ab=page.getByRole('button',{name,exact:true}).last(); await ab.waitFor({timeout:10000}); await ab.click(); await page.waitForTimeout(2500); };
await page.goto('https://link.inpock.co.kr/admin/manager'); await page.locator('article').first().waitFor({timeout:20000}).catch(()=>{});
const before=await acctOf();
if (before!==want) { await sw(want); await page.goto('https://link.inpock.co.kr/admin/manager'); await page.locator('article').first().waitFor({timeout:20000}); }
const acct=await acctOf(); const arts=[];
for (const a of await page.locator('article').all()) arts.push(await a.innerText());
const main=(await page.locator('main').innerText()).slice(0,800);
if (before && before!==want && acct===want) await sw(before);
console.log('RESULT:'+Buffer.from(JSON.stringify({before, acct, main, arts})).toString('base64'));
"""


def aside(js):
    out = subprocess.run(["aside", "repl", "--account", "u1", " ".join(js.split("\n"))],
                         capture_output=True, text=True, timeout=300).stdout
    line = next((l for l in out.splitlines() if l.startswith("RESULT:")), None)
    if not line:
        raise RuntimeError("Aside 읽기 실패(Aside 실행·로그인 확인): " + out[-300:])
    return json.loads(base64.b64decode(line[7:].strip()))


def notify(msg, title="하우제로 주간보드"):
    q = lambda x: '"' + x.replace("\\", "").replace('"', "'") + '"'
    subprocess.run(["osascript", "-e", f"display notification {q(msg)} with title {q(title)}"])


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True, text=True).stdout


def main(push=True):
    day = dt.datetime.now(KST).date().isoformat()
    data = ROOT / "data"
    g = aside(GRID_JS)
    if len(g["grid"]) < max(10, g["loaded"] - 2):  # 전부 못 모았으면 보드를 덮지 않는다
        raise RuntimeError(f"릴스 {len(g['grid'])}/{g['loaded']}편만 읽힘 — 인스타 로그인·hypeduck 확인")
    json.dump(g["grid"], open(data / f"grid_{day}.json", "w"), ensure_ascii=False, indent=1)
    num = lambda s: int(str(s).replace(",", "")) if s else None
    json.dump({"followers": num(g["followers"]), "posts": num(g["posts"])}, open(data / f"account_{day}.json", "w"))
    ip = aside(INPOCK_JS)
    if ip["acct"] != "howzero":
        raise RuntimeError(f"인포크 계정이 howzero가 아님({ip['acct']})")
    json.dump(ip, open(data / f"inpock_{day}.json", "w"), ensure_ascii=False, indent=1)
    subprocess.run([sys.executable, "fetch_posts.py", f"data/grid_{day}.json"], cwd=ROOT, check=True)
    out = subprocess.run([sys.executable, "build.py", day], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    print(out)
    b = json.load(open(ROOT / "board.json"))
    w = b["weeks"][0]
    pending = [r for r in b["reels"] if r["idx"] >= 2 and not r.get("why")]
    msg = f"지난주 {w['n']}편 · 지수 중앙 {w['med_idx']}배 · 터진 편 {w['hits']}"
    if pending:
        msg += f" · 해설 대기 {len(pending)}편"
    if push:
        git("add", "board.json")
        if git("status", "--porcelain", "board.json").strip():
            git("commit", "-q", "-m", f"weekly board {day}")
            git("push", "-q")
    notify(msg)
    print(msg)


if __name__ == "__main__":
    try:
        main("--no-push" not in sys.argv)
    except Exception as e:
        traceback.print_exc()
        notify(f"실패: {str(e)[:120]}")
        sys.exit(1)
