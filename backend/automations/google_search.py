def render_google_search_script() -> str:
    return """
import asyncio
from urllib.parse import urlencode
from playwright.async_api import async_playwright

query = params.get("query", "")

async def dismiss_consent(page):
    labels = [
        "Accept all",
        "I agree",
        "Agree",
        "Accept",
        "Reject all",
    ]
    for label in labels:
        try:
            await page.get_by_role("button", name=label).click(timeout=1500)
            return
        except Exception:
            pass

async def collect_results(page):
    return await page.evaluate(\"\"\"
() => {
  const seen = new Set();
  return Array.from(document.querySelectorAll('a'))
    .map((anchor) => {
      const heading = anchor.querySelector('h3');
      if (!heading) return null;
      const title = heading.innerText && heading.innerText.trim();
      const link = anchor.href;
      if (!title || !link || seen.has(link)) return null;
      seen.add(link);
      return { title, link };
    })
    .filter(Boolean)
    .slice(0, 5);
}
\"\"\")

async def run():
    if not query:
        emit_result({"ok": False, "error": "Missing search query"})
        return

    launch_args = {}
    if browser_path:
        launch_args["executable_path"] = browser_path

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless, **launch_args)
        page = await browser.new_page()
        search_url = "https://www.google.com/search?" + urlencode({"q": query, "hl": "en", "pws": "0"})
        await page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
        await dismiss_consent(page)

        try:
            await page.wait_for_selector("h3", timeout=20000)
        except Exception:
            await page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_load_state("networkidle", timeout=15000)

        results = await collect_results(page)
        if not results:
            emit_result({
                "ok": False,
                "error": "Google loaded, but no result headings were found.",
                "title": await page.title(),
                "url": page.url,
                "bodyPreview": (await page.locator("body").inner_text(timeout=5000))[:1000],
            })
        else:
            emit_result(results)
        await browser.close()

asyncio.run(run())
"""


def load_automation_script(name: str) -> str:
    if name == "google_search":
        return render_google_search_script()
    raise KeyError(f"Automation '{name}' not found")
