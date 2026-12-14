"""Exercise both calculus routes in an isolated browser against a running preview."""
import argparse
from playwright.sync_api import sync_playwright

CALCULUS = '07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee'


def verify(page, url):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.set_default_timeout(6500)

    def click(action, key=None):
        arg = '' if key is None else f'[data-id="{key}"]'
        page.locator(f'[data-a="{action}"]{arg}:visible').first.click()

    def enter(answers, target):
        page.goto(url + '?book=' + CALCULUS + '&open=case')
        click('diagnose')
        for choice in answers:
            click('chooseReply', choice)
        click('acceptGap')
        assert page.input_value('#page') == str(target)

    def finish(answers):
        for choice in answers:
            click('answerStep', choice)
            click('finishStep')
        assert page.input_value('#page') == '228'
        click('composeTrail')

    enter([0, 1], 226)
    finish([1, 2])
    assert '图 6.2' in page.inner_text('#nbPaper')
    click('nbSave')
    enter([0, 0, 2], 225)
    click('detour', 18)
    assert page.input_value('#page') == '83'
    finish([2, 1, 2])
    assert '只要可积就可以' in page.inner_text('#nbPaper')
    assert 'PDF 83' in page.inner_text('#nbPaper')
    click('nbDrop')
    click('nbDown')
    first = page.locator('.nbPiece strong').first.inner_text()
    page.fill('#nbThought', '连续性让函数不跳过中间值。')
    page.fill('#nbTitle', '平均高度能取到吗？')
    click('nbPreview')
    with page.expect_download() as download:
        click('nbExport')
    content = download.value.path().read_text('utf8')
    assert 'PDF 83' in content and '只要可积就可以' not in content
    click('nbSave')
    page.reload()
    if page.locator('#notebook[open]').count():
        click('nbClose')
    if page.locator('#reader').count():
        if page.locator('aside:visible').count():
            click('close')
        click('switchBook')
    click('archive')
    click('archiveTab', 'memo')
    assert page.locator('.nbFile').count() == 2
    click('openNotebook')
    assert first == page.locator('.nbPiece strong').first.inner_text()
    assert '连续性让函数不跳过中间值' in page.inner_text('#notebook')
    page.locator('.nbLink').filter(has_text='PDF 83').first.click()
    assert page.input_value('#page') == '83'
    page.locator('[data-a=navBack]:visible').click()
    click('nbEdit')
    page.set_viewport_size({'width': 390, 'height': 844})
    click('nbSwitch')
    page.fill('#nbSearch', 'PDF 83')
    assert page.locator('.nbChoice').count() > 0
    click('nbSwitch')
    page.fill('#nbThought', '未完成的草稿')
    page.reload()
    if page.locator('#notebook[open]').count():
        click('nbClose')
    if page.locator('#reader').count():
        if page.locator('aside:visible').count():
            click('close')
        click('switchBook')
    click('archive')
    click('archiveTab', 'memo')
    click('openNotebook')
    assert page.input_value('#nbThought') == '未完成的草稿'
    assert not errors, errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:5205/')
    parser.add_argument('--channel', default='msedge')
    args = parser.parse_args()
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel=args.channel, headless=True)
        try:
            verify(browser.new_page(), args.url)
            print('Notebook checks passed.')
        finally:
            browser.close()
