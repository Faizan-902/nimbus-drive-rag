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
    assert (
        page.locator("details a")
        .first.get_attribute("href")
        .startswith("https://drive.google.com/open?id=")
    )
    click("New question")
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
    print("Browser errors", errors)
    assert not errors
    b.close()
