"""Drives the panels in DEMO mode (CPU-only headless Chromium): pickers, New project, titles, warnings, Brea's bubble.
Screenshots go to screens/panels/. Every check must PASS."""
import os,sys
from pathlib import Path
H=Path(__file__).resolve().parent.parent;os.environ["PLAYWRIGHT_BROWSERS_PATH"]=str(H/".venv"/"pw-browsers")
from playwright.sync_api import sync_playwright
out=Path(sys.argv[1] if len(sys.argv)>1 else H/"screens"/"panels");out.mkdir(exist_ok=True,parents=True);errs=[];bad=[];say=lambda n,ok:(print(("PASS " if ok else "FAIL ")+n),ok or bad.append(n))
with sync_playwright() as p:
    b=p.chromium.launch(headless=True,args=["--disable-gpu","--mute-audio"])
    for name,(w,h,t) in {"desktop":(1440,900,False),"phone":(412,915,True)}.items():
        c=b.new_context(viewport={"width":w,"height":h},has_touch=t,is_mobile=t);pg=c.new_page();pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.goto((H/"static/index.html").as_uri());pg.wait_for_timeout(500)
        go=lambda k:(pg.evaluate("k=>window.__switchboard.go(k)",k),pg.wait_for_timeout(1300))
        shot=lambda n:pg.screenshot(path=str(out/f"{n}_{name}.jpg"),type="jpeg",quality=84)
        act=lambda a,arg="":pg.evaluate("([a,g])=>{const b=document.createElement('button');b.dataset.act=a;b.dataset.arg=g;document.body.appendChild(b);b.click();b.remove()}",[a,arg])
        go("bench");act("benchScreen","2");pg.wait_for_timeout(500);say("no native select",pg.locator("select").count()==0)
        pg.click("#jLane_pk .pk-b");pg.wait_for_timeout(300);shot("p1_picker")
        opts=pg.locator("#jLane_pk .pk-o").all_inner_texts();say("lanes locked text",any("locked" in o for o in opts))
        pg.keyboard.press("Home");pg.keyboard.press("Enter");pg.wait_for_timeout(500);say("keyboard picks New project",pg.locator("#jNew").count()==1);shot("p2_newproject")
        pg.fill("#jNew","Gift cards");pg.click("text=Make the folder");pg.wait_for_timeout(700);say("project made + selected",pg.locator("#jLane").input_value()=="P_GIFT_CARDS")
        pg.fill("#jPrompt","Please write the first page for the gift cards.");pg.fill("#jArt","page.md");pg.click("[data-act=sendJob]");pg.wait_for_timeout(2600);shot("p3_bench_running")
        say("title on plate","Write the first page" in pg.inner_text("#room-bench"))
        act("benchScreen","1");pg.wait_for_timeout(500);shot("p4_bench_panel")
        pg.keyboard.press("Escape");pg.wait_for_timeout(400);act("benchScreen","3");pg.wait_for_timeout(400);pg.fill("#jPrompt","x");
        say("same-area warning","Another job is building" in pg.inner_text("#shBody"));shot("p5_warning")
        pg.click("#jLane_pk .pk-b");pg.keyboard.press("Escape");pg.wait_for_timeout(200);say("Esc closes only the picker",pg.locator("#sheet.on").count()==1 and not pg.locator("#jLane_pk .pk-l").is_visible())
        pg.keyboard.press("Escape");pg.wait_for_timeout(400);act("shelf");pg.wait_for_timeout(500);shot("p6_shelf")
        pg.keyboard.press("Escape");pg.wait_for_timeout(400);pg.click("#brea");pg.wait_for_timeout(500);pg.fill("#bMsg","Can you plan the gift card page?");pg.click("[data-act=breaSay]");pg.wait_for_timeout(600);shot("p7_brea")
        say("Brea polite off","Danny" in pg.inner_text("#bChat"));say("mic disabled",pg.locator(".mic").is_disabled())
        say("video playing",pg.evaluate("()=>{const v=document.querySelector('#brea video');return !!v&&!v.paused&&v.muted&&v.loop}"))
        pg.click("text=Show today's summary");pg.wait_for_timeout(500);shot("p8_summary")
        pg.keyboard.press("Escape");pg.wait_for_timeout(300);pg.click("#brea");pg.wait_for_timeout(400);pg.click("text=Open the Approval desk");pg.wait_for_timeout(1300);say("goes to desk + closes",pg.locator("#room-desk.on").count()==1 and pg.locator("#sheet.on").count()==0)
        go("architect");act("offSign","architect");pg.wait_for_timeout(400);shot("p9_offsign")
        pg.keyboard.press("Escape");pg.wait_for_timeout(300);go("bay");act("case","1");pg.wait_for_timeout(500);pg.evaluate("document.querySelector('#sStep_pk').scrollIntoView()");pg.click("#sStep_pk .pk-b");pg.wait_for_timeout(300);shot("p10_case")
        pg.keyboard.press("Escape");pg.keyboard.press("Escape");pg.wait_for_timeout(300);pg.click("#listBtn");pg.wait_for_timeout(400);shot("p11_list");say("list over bubble",pg.evaluate("()=>{const r=document.querySelector('#brea').getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2).closest('#list')!==null}"))
        say("back button stays",(pg.go_back() or True) and "index.html" in pg.url)
        c.close()
    c=b.new_context(reduced_motion="reduce",viewport={"width":412,"height":915});pg=c.new_page();pg.goto((H/"static/index.html").as_uri());pg.wait_for_timeout(500)
    say("reduced motion: still, no video",pg.locator("#brea video").count()==0 and pg.locator("svg.tubes animateTransform").count()==0)
    b.close()
print("errors:",sorted(set(errs)));sys.exit(1 if bad or errs else 0)
