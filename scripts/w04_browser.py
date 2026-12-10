"""Real Chromium smoke test with synthetic data; never navigate to provider sites."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

BASE="http://127.0.0.1:8765"
PAGES=["/","/discover/live","/saved","/applications","/applications?view=board",
       "/applications/1","/compare?ids=1,2","/profile/advanced","/match","/assistant",
       "/notifications","/settings","/profile/versions","/assistant/attach","/profile/versions/1","/assistant/drafts/1"]

def main():
    output=Path("browser-artifacts"); output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        env={**os.environ,"CAREER_DB":str(Path(tmp)/"synthetic.sqlite3")}
        server=subprocess.Popen([sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8765"],env=env)
        try:
            for _ in range(100):
                try:
                    with urlopen(BASE,timeout=1) as response:
                        if response.status==200: break
                except OSError: time.sleep(.1)
            else: raise RuntimeError("Local server did not start")
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
                page.route("**/*",lambda route: route.continue_() if route.request.url.startswith(BASE+"/") else route.abort())
                page.goto(BASE)
                page.keyboard.press("Tab")
                assert page.locator(":focus").inner_text()=="Skip to content"
                page.keyboard.press("Enter")
                assert page.locator(":focus").get_attribute("id")=="main"
                for title,url in [("Synthetic Analyst","https://example.test/1"),("Synthetic Support","https://example.test/2")]:
                    page.goto(BASE)
                    page.get_by_text("Add a job you found manually",exact=True).click()
                    form=page.locator('form[action="/jobs"]')
                    form.locator('[name=title]').fill(title)
                    form.locator('[name=company]').fill("Example Studio")
                    form.locator('[name=url]').fill(url)
                    form.locator('[name=skills]').fill("sql,excel")
                    form.get_by_role("button").click()
                    assert page.url.endswith("/saved")
                page.locator('input[name=ids]').nth(0).check()
                page.locator('input[name=ids]').nth(1).check()
                page.get_by_role("button",name="Compare selected").click()
                assert page.get_by_role("heading",name="Compare opportunities").is_visible()
                page.goto(BASE+"/applications/1")
                page.locator('select[name=status]').select_option("Applied")
                page.locator('input[name=confirm_applied]').check()
                page.get_by_role("button",name="Save application details").click()
                assert page.locator('select[name=status]').input_value()=="Applied"
                page.goto(BASE+"/profile/advanced")
                page.locator('textarea[name=skills]').fill("sql,excel")
                page.locator('form[action="/profile/confirm"]').get_by_role("button").click()
                page.goto(BASE+"/profile/versions")
                page.locator('input[name=name]').fill("Synthetic profile")
                page.get_by_role("button",name="Save profile version").click()
                assert page.get_by_text("Synthetic profile",exact=True).is_visible()
                page.goto(BASE+"/assistant/attach?application_id=1")
                page.locator('input[name=title]').fill("Synthetic notes")
                page.locator('textarea[name=content]').fill("Example interview notes")
                page.get_by_role("button",name="Save text document").click()
                assert page.get_by_text("Synthetic notes",exact=True).is_visible()
                for width in [390,768,1024,1440]:
                    page.set_viewport_size({"width":width,"height":900})
                    for index,path in enumerate(PAGES):
                        response=page.goto(BASE+path)
                        assert response and response.status==200,(width,path)
                        assert page.locator("main").count()==1
                        assert page.locator("nav[aria-label='Main navigation']").count()==1
                        dimensions=page.evaluate("({scroll:document.documentElement.scrollWidth,viewport:innerWidth})")
                        assert dimensions["scroll"]<=dimensions["viewport"]+1,(width,path,dimensions)
                        if path in ("/","/discover/live","/applications?view=board","/profile/advanced","/settings","/profile/versions","/assistant/drafts/1"):
                            page.screenshot(path=str(output/f"{width}-{index}.png"),full_page=True)
                browser.close()
            print("W04 browser smoke passed: 16 routes at 4 widths, keyboard skip link, manual import, comparison and confirmed application.")
        finally:
            server.terminate()
            server.wait(timeout=15)

if __name__=="__main__":
    main()
