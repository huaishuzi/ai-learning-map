"""Check the portable C textbook in an isolated Edge profile after importing it."""
import argparse
from playwright.sync_api import sync_playwright

BOOK = '7af8b61e5371599e40293a63825080158d3203e77264ec39ffe4e89dc75e49ba'


def verify(page, url):
    errors = []
    page.set_default_timeout(10000)
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    requests = []
    page.on('request', lambda req: requests.append(req.url))

    def click(action, key=None):
        attr = '' if key is None else f'[data-id="{key}"]'
        page.locator(f'[data-a="{action}"]{attr}:visible').first.click()

    page.goto(url)
    page.wait_for_selector('.library')
    cards = page.locator('.volume')
    card = cards.filter(has_text='C Primer Plus')
    assert card.count() == 1
    titles = cards.locator('h2').all_text_contents()
    assert card.locator('img').get_attribute('src') == f'/books/{BOOK}/cover.jpg'
    card.locator('.openBook').click()
    page.wait_for_selector('#paper canvas')
    assert page.input_value('#page') == '1'
    click('fullsearch')
    page.fill('#fulltext', 'sizeof')
    page.press('#fulltext', 'Enter')
    page.wait_for_selector('#hits [data-a=hit]')
    assert page.locator('#hits [data-id="312"]').count() == 1
    click('close')
    click('shelf')
    click('explore')
    assert 'sizeof' in page.inner_text('.caseHero')
    click('beginTrail')
    assert page.input_value('#page') == '312'
    click('diagnose')
    assert 'sizeof' in page.inner_text('#content')
    click('close')
    click('map')
    click('info')
    assert '数组传参' in page.inner_text('#content')
    click('close')
    click('chat')
    click('ask', 6)
    page.get_by_text('数组形参会调整成指针', exact=False).or_(
        page.get_by_text('数组形参会调整为指针', exact=False)).first.wait_for()
    click('close')
    click('shelf')
    if len(titles) > 1:
        other = cards.filter(has_not_text='C Primer Plus').first
        other.locator('.openBook').click()
        page.wait_for_selector('#paper canvas')
        click('shelf')
        card.locator('.openBook').click()
        page.wait_for_selector('#paper canvas')
        assert page.input_value('#page') == '312'
    for asset in ['book.pdf', 'cover.jpg', 'pages.json']:
        assert any(f'/books/{BOOK}/{asset}' in link for link in requests)
    assert not any(link.endswith(('/data/book.js','/textbook.pdf','/primer-pages.txt')) for link in requests)
    assert not errors, errors
    print('Portable book checks passed', titles)


def verify_upgrade(page, url):
    page.add_init_script('''if (!localStorage.getItem("learning.studio.v1.work")) {
        localStorage.setItem("learning.studio.v1.work", JSON.stringify({
            started:true, page:312, bookmarks:[312], memo:[{text:"旧版笔记",page:312}]
        }))
    }''')
    page.goto(url + '?book=' + BOOK + '&open=read')
    page.wait_for_selector('#paper canvas')
    assert page.input_value('#page') == '312'
    assert page.locator('[data-a=mark].marked').count() == 1
    page.locator('[data-a=shelf]:visible').first.click()
    page.locator('nav [data-a=archive]').click()
    assert '旧版笔记' in page.inner_text('#surface')
    print('Previous reading position, bookmark and note restored.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:5221/')
    parser.add_argument('--channel', default='msedge')
    args = parser.parse_args()
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel=args.channel, headless=True)
        try:
            verify(browser.new_page(), args.url)
            verify_upgrade(browser.new_page(), args.url)
        finally:
            browser.close()
