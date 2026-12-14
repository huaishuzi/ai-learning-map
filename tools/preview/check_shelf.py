"""Verify that a previous book, a reference and a small viewport never hide the shelf."""
import argparse
from playwright.sync_api import sync_playwright

CALCULUS = '07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee'


def verify(page, url):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.set_default_timeout(9000)

    def button(action, key=None):
        opt = '' if key is None else f'[data-id="{key}"]'
        return page.locator(f'[data-a="{action}"]{opt}:visible').first

    def shelf():
        page.wait_for_selector('.library .volume')
        titles = page.locator('.volumeDesc h2').all_text_contents()
        assert any('微积分' in s for s in titles)
        return titles

    page.goto(url)
    titles = shelf()
    page.goto(url + '?book=' + CALCULUS + '&open=practice')
    button('pracOpen', 'calc-01').click()
    button('pracChoice', 1).click()
    button('pracPage').click()
    page.wait_for_selector('#paper canvas')
    button('shelf').click()
    assert shelf() == titles
    button('navBack').click()
    page.wait_for_selector('#paper canvas')
    button('navBack').click()
    page.wait_for_selector('.pcChoice button[aria-pressed=true]')
    page.goto(url)
    assert shelf() == titles
    assert '微积分' in button('switchBook').get_attribute('aria-label')
    page.set_viewport_size({'width': 390, 'height': 844})
    page.locator('.volume').filter(has_text='微积分').locator('.openBook').click()
    page.wait_for_selector('#paper canvas')
    for mode in ['reader', 'split']:
        if mode == 'split':
            button(mode).click()
        assert '书架' in button('shelf').inner_text()
        button('shelf').click()
        assert shelf() == titles
        if mode == 'reader':
            page.locator('.volume').filter(has_text='微积分').locator('.openBook').click()
    assert not errors, errors
    print('Shelf navigation passed.', len(titles), 'books')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:5221/')
    parser.add_argument('--channel', default='msedge')
    args = parser.parse_args()
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel=args.channel, headless=True)
        try:
            verify(browser.new_page(), args.url)
        finally:
            browser.close()
