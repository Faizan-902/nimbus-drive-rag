from playwright.sync_api import expect, sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, channel="chrome")
    page = b.new_page(viewport={"width": 1230, "height": 810})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=3500)

    def visible(text):
        page.get_by_text(text, exact=False).last.wait_for(timeout=90000)

    click("Switch to dark mode")
    page.reload(wait_until="networkidle")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    click("Switch to light mode")
    click("Toggle documents")
    expect(page.locator("#filter")).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator("#sidebar")).to_be_hidden()
    click("Sync Drive")
    visible("No documents changed")
    click("Details")
    visible("83 searchable passages")
    click("Close")
    click("Shuffle")
    visible("When are supplier deliveries?")
    click("Shuffle")
    click("What is our refund policy?")
    expect(page.locator(".answer").last).to_contain_text("14 days", timeout=90000)
    page.locator("summary").first.click()
    visible("Open in Google Drive")
    expect(page.locator("mark").first).to_have_text("14 days")
    click("Edit question")
    expect(page.locator("#query")).to_have_value("What is our refund policy?")
    page.keyboard.press("Control+k")
    expect(page.locator("#welcome")).to_be_visible()
    click("Recent questions")
    page.locator("dialog .pick").first.click()
    expect(page.locator("#query")).to_have_value("What is our refund policy?")
    click("Ask question")
    expect(page.locator(".answer").last).to_contain_text("14 days", timeout=90000)
    page.locator("summary").first.click()
    assert (
        page.locator("details a")
        .first.get_attribute("href")
        .startswith("https://drive.google.com/open?id=")
    )
    click("New question")
    click("Toggle documents")
    page.locator("#filter").fill("leave")
    assert page.locator("#files button").count() == 1
    page.locator("#files button").click()
    visible("How many earned leaves")
    page.locator("#query").fill("How many earned leaves does an intern get?")
    page.locator("#query").press("Enter")
    expect(page.locator(".answer").last).to_contain_text("6", timeout=90000)
    page.locator("#scope").click()
    page.locator("dialog .pick").first.click()
    page.locator("#query").fill("What is our stock option policy?")
    click("Ask question")
    visible("couldn't find")
    click("New question")
    page.set_viewport_size({"width": 375, "height": 760})
    click("Toggle documents")
    click("4 skipped files")
    visible("Password protected")
    click("Close")
    click("Close navigation")
    click("How to use Nimbus")
    click("Close")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    # Simulate a transient model failure and check recovery without stopping Ollama.
    page.route(
        "**/ask",
        lambda route: route.fulfill(status=503, json={"detail": "Model unavailable"}),
        times=1,
    )
    page.locator("#query").fill("What is our refund policy?")
    click("Ask question")
    visible("Model unavailable")
    click("Try again")
    expect(page.locator(".answer").last).to_contain_text("14 days", timeout=90000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator("summary").last.click()
    expect(page.locator("details[open]")).to_be_visible()
    assert (
        page.locator("details[open]").bounding_box()["y"]
        + page.locator("details[open]").bounding_box()["height"]
        <= page.locator("#composer").bounding_box()["y"]
    )
    click("New question")
    click("Recent questions")
    page.locator("dialog .pick").filter(has_text="intern").click()
    expect(page.locator("#scopeLabel")).to_have_text("Leave Policy")
    click("Recent questions")
    click("Clear recent questions")
    click("Recent questions")
    assert page.locator("dialog .pick").count() == 0
    print("Browser errors", errors)
    assert not errors
    b.close()
