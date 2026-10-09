"""An end-to-end smoke check. Start the local server on port 8000 first."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 1100})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8000", wait_until="networkidle")
        page.click("#sample")
        page.wait_for_function('document.querySelector("#generate").disabled === false')
        page.click("#generate")
        page.wait_for_selector("#content:not([hidden])")
        assert page.locator(".life").count() == 1
        assert "Vela" in page.locator("#story-title").inner_text()
        page.locator(".life .fact-details summary").click()
        page.locator(".life .fact-details button").first.click()
        assert page.locator("#evidence-dialog").is_visible()
        assert "evidence" in page.locator("#evidence-data").inner_text()
        page.click("#close-dialog")
        assert "bomb-objective" in page.locator("#summary").inner_text()
        page.locator("#overall-feedback > details > summary").click()
        assert "Post-round action" in page.locator("#overall-feedback").inner_text()
        page.select_option("#writer", "openai")
        assert page.locator("#model-controls").is_visible()
        assert "incurs API charges" in page.locator("#model-controls").inner_text()
        page.select_option("#writer", "local")
        page.click('[data-mode="team"]')
        page.click("#generate")
        page.wait_for_function('document.querySelectorAll(".life").length === 2')
        page.select_option("#round", "1")
        assert "Counter-Terrorist side" in page.locator(".life").first.inner_text()
        page.screenshot(path=str(ROOT / "examples/preview-desktop.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=str(ROOT / "examples/preview-mobile.png"), full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.set_viewport_size({"width": 1280, "height": 1100})
        demo = ROOT / "data/public-test.dem"
        if demo.exists():
            page.set_input_files("#file", str(demo))
            page.wait_for_function('document.querySelector("#source").textContent.includes("public-test.dem")', timeout=60000)
            page.click('[data-mode="player"]')
            options = page.locator("#selection option").all_text_contents()
            index = next(i for i, name in enumerate(options) if name.startswith("NIGHTSOUL"))
            page.select_option("#selection", index=index)
            page.click("#generate")
            page.wait_for_function('document.querySelector("#story-title").textContent === "NIGHTSOUL"')
            assert page.locator("#round option").count() == 10
            page.select_option("#round", "9")
            assert "surrender" in page.locator("#scenes").inner_text()
            with page.expect_download() as info:
                page.click("#download-md")
            info.value.save_as(str(ROOT / "output/browser-export.md"))
        assert not errors, errors
        browser.close()
    print("Browser checks passed: player/team, side swap, evidence, mobile, real demo upload, and text download.")


if __name__ == "__main__":
    main()
