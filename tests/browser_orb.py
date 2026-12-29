"""Optional Chrome checks for 3D rendering, accessibility and the no-GPU path."""

import os

from playwright.sync_api import expect, sync_playwright

URL = "http://127.0.0.1:" + os.getenv("NIMBUS_PORT", "8000")


def run():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(
            reduced_motion="reduce", viewport={"width": 1360, "height": 900}
        )
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("""window.draws=0;
        const draw=WebGL2RenderingContext.prototype.drawArrays;
        WebGL2RenderingContext.prototype.drawArrays=function(...args){
           window.draws++;
           return draw.apply(this,args);
        };""")
        page.goto(URL, wait_until="networkidle")
        orb = page.locator("#orb")
        expect(orb).to_have_attribute("data-render", "webgl")
        expect(orb).to_have_accessible_name("Play 3D rotation")

        def idle():
            page.wait_for_timeout(100)
            n = page.evaluate("draws")
            page.wait_for_timeout(300)
            assert page.evaluate("draws") == n

        idle()
        initial = orb.screenshot()
        orb.press("ArrowRight")
        assert initial != orb.screenshot()
        box = orb.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        before = orb.screenshot()
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 60, y - 24, steps=6)
        page.mouse.up()
        assert before != orb.screenshot()
        expect(orb).to_have_accessible_name("Play 3D rotation")
        orb.click()
        expect(orb).to_have_accessible_name("Pause 3D rotation")
        page.wait_for_function(
            "n => draws > n + 2", arg=page.evaluate("draws"), timeout=3500
        )
        orb.press("Space")
        idle()
        page.emulate_media(reduced_motion="no-preference")
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(200)
        fps = page.evaluate(
            """async()=>{let t=performance.now(),n=draws;await new Promise(r=>setTimeout(r,1500));return (draws-n)*1000/(performance.now()-t)}"""
        )
        print("Mobile viewport draws per second", round(fps, 1))
        assert 0 < fps < 33
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#query").fill("What is our refund policy?")
        page.locator("#query").press("Enter")
        expect(orb).to_be_hidden()
        idle()
        expect(page.locator(".answer")).to_contain_text("14 days", timeout=90000)
        page.locator("#new").click()
        page.wait_for_function(
            "n => draws > n+1", arg=page.evaluate("draws"), timeout=3500
        )
        lost = page.evaluate(
            """()=>{window.ext=document.querySelector('canvas').getContext('webgl2').getExtension('WEBGL_lose_context');if(ext)ext.loseContext();return !!ext}"""
        )
        if lost:
            expect(orb.locator("img")).to_be_visible()
            page.evaluate("ext.restoreContext()")
            expect(orb).to_have_attribute("data-render", "webgl")
            page.wait_for_function(
                "n => draws > n", arg=page.evaluate("draws"), timeout=3500
            )
        print("WebGL context restoration tested", lost)
        browser.close()

        fallback = p.chromium.launch(
            channel="chrome", headless=True, args=["--disable-webgl"]
        )
        page = fallback.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="networkidle")
        expect(page.locator("#orb img")).to_be_visible()
        expect(page.locator("#orb canvas")).to_be_hidden()
        page.locator("#query").fill("What is our refund policy?")
        page.locator("#query").press("Enter")
        expect(page.locator(".answer")).to_contain_text("14 days", timeout=90000)
        fallback.close()
    assert not errors, errors
    print(
        "PASS rotation, pause, reduced motion, visibility, mobile viewport and SVG fallback"
    )


if __name__ == "__main__":
    run()
