"""Playwright verification for navigation alignment, non-overlapping personal map, lossless peek, RAG, mastery, and math."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

CALCULUS = "07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee"
NETWORK = "7911111c76c1dfa750b1c603437e369ce2d384c7dbd713939efa42497462314b"


def verify(page, url, shot_dir=None):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(9000)

    def click(action, key=None):
        arg = "" if key is None else f'[data-id="{key}"]'
        page.locator(f'[data-a="{action}"]{arg}:visible').first.click()

    def snap(name):
        if shot_dir:
            page.screenshot(path=str(Path(shot_dir) / f"verify_{name}.png"))

    # 1. Landing screen must highlight "探索" in nav (not "概览").
    page.goto(url + "?book=" + CALCULUS)
    page.wait_for_selector("nav .active")
    assert page.inner_text("nav .active").strip() == "探索"
    snap("explore")

    # 2. Switch to "概览" (home) and verify balanced card layout.
    click("home")
    assert page.inner_text("nav .active").strip() == "概览"
    page.locator(".masteryCard").wait_for()
    snap("home")

    # 3. Establish reading progress p.12, peek p.226 from Practice, verify lossless return & no typo.
    page.goto(url + "?book=" + CALCULUS + "&open=read")
    page.wait_for_selector("#paper canvas")
    page.evaluate("movePage(12)")
    assert page.evaluate("state.page") == 12

    page.evaluate("go('practice')")
    click("pracOpen", "calc-01")
    page.fill("#pcText", "无损查阅测试草稿")
    click("pracChoice", 1)
    click("pracReveal")
    click("pracRate", 2)
    sol_text = page.inner_text(".pcSolutions")
    assert "3 天后复习" in sol_text and "后后" not in sol_text
    click("pracPage")
    page.wait_for_selector("#paper canvas")
    assert page.input_value("#page") == "226"
    assert page.evaluate("state.page") == 12, "peekPage must not overwrite saved state.page"
    snap("peek")
    page.click("#practiceReturn")
    assert page.input_value("#pcText") == "无损查阅测试草稿"

    click("pracBack")
    page.locator(".pcMastery").wait_for()
    assert "已做 1 题" in page.inner_text(".pcMastery")
    snap("practice")

    # 4. Verify math renderer safely renders LaTeX & escapes HTML.
    rendered = page.evaluate("(s) => renderRich(s)", "若 $F'(x) = f(x)$ 且 <script>alert(1)</script>")
    assert "mathInline" in rendered and "<script>" not in rendered

    # 5. Verify Mastery Map banner does NOT overlap .graphbar and local toggle remains clickable.
    click("map")
    click("personal")
    page.locator(".masteryBar").wait_for()
    gb = page.locator(".graphbar").bounding_box()
    mb = page.locator("#graph .masteryBar").bounding_box()
    zb = page.locator("#graph .zoom").bounding_box()
    assert mb["y"] >= gb["y"] + gb["height"], f"masteryBar overlaps graphbar: {mb} vs {gb}"
    assert mb["x"] >= zb["x"] + zb["width"], f"masteryBar overlaps zoom: {mb} vs {zb}"
    page.wait_for_timeout(750)
    snap("personal_map")
    click("local")
    assert page.locator("#graph .switch .on").inner_text().strip() == "知识关系"

    # 6. Verify Shelf displays book titles in grid view and Archive uses h1.
    page.evaluate("go('shelf')")
    page.locator(".library .volumeDesc h2").first.wait_for()
    assert page.locator(".library .volumeDesc h2").first.is_visible()
    snap("shelf")
    click("archive")
    assert page.locator("h1").inner_text().strip() == "笔记"

    # 7. Verify client-side BM25 RAG works on Calculus AND generalizes to Networks.
    rag_calc = page.evaluate("rag.retrieve('积分中值定理 平均高度', {topK: 3})")
    assert len(rag_calc["passages"]) >= 1 and rag_calc["elapsedMs"] < 500
    page.goto(url + "?book=" + NETWORK + "&open=read")
    page.wait_for_selector("#paper canvas")
    rag_net = page.evaluate("rag.retrieve('浏览器 缓存 304 HTTP', {topK: 3})")
    assert len(rag_net["passages"]) >= 1 and rag_net["totalPages"] > 0

    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5205/")
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--shots", default="")
    args = parser.parse_args()
    if args.shots:
        Path(args.shots).mkdir(parents=True, exist_ok=True)
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel=args.channel, headless=True)
        try:
            verify(browser.new_page(viewport={"width": 1300, "height": 900}), args.url, args.shots or None)
            print("Enhancement checks passed.")
        finally:
            browser.close()
