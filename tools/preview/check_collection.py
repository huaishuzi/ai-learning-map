"""Run with the calculus book installed. Use an isolated browser without a cloud account."""
import argparse
from playwright.sync_api import sync_playwright

CALCULUS = '07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee'


def verify(page, url):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.set_default_timeout(9000)

    def click(action, key=None):
        arg = '' if key is None else f'[data-id="{key}"]'
        page.locator(f'[data-a="{action}"]{arg}:visible').first.click()

    def crop():
        box = page.locator('.cropOverlay').bounding_box()
        x, y = box['x'], max(0, box['y'])
        page.mouse.move(x + box['width'] * .11, y + 115)
        page.mouse.down()
        page.mouse.move(x + box['width'] * .88, y + 215, steps=8)
        page.mouse.up()
        page.wait_for_selector('#refiner[open]')

    base = url + '?book=' + CALCULUS + '&open='
    page.goto(base + 'practice')
    assert page.locator('.pcRow').count() == 30
    click('pracOpen', 'calc-01')
    click('pracChoice', 0)
    page.fill('#pcText', '检查草稿')
    click('pracReveal')
    click('pracGap')
    click('pracPage')
    page.wait_for_selector('#paper canvas')
    page.click('[data-a=navBack]')
    assert page.input_value('#pcText') == '检查草稿'
    assert '没有答对' in page.inner_text('.pcSolutions')
    click('pracClip', 0)
    click('pracBack')
    click('pracGroup', 'wrong')
    assert page.locator('.pcRow').count() == 1
    click('pracGroup', 'all')
    click('pracReview')
    assert '1 / 2' in page.inner_text('.pcNav')
    click('pracMove', 1)
    assert '2 / 2' in page.inner_text('.pcNav')
    click('pracBack')
    click('inbox')
    click('beginCrop')
    crop()
    click('rfCollect')
    click('inbox')
    click('toggleClips')
    click('compileClips')
    assert page.locator('#nbPaper img').count() == 1
    page.select_option('#nbScope', 'exercise')
    assert '我的选择 A' in page.inner_text('#nbPool')
    with page.expect_download() as export:
        click('nbExport')
    assert 'data:image/jpeg;base64,' in export.value.path().read_text('utf8')
    click('nbSave')
    page.reload()
    click('archive')
    click('archiveTab', 'inbox')
    page.wait_for_selector('.clipImage')
    click('makeCard')
    click('rfAI')
    assert '未连接' in page.inner_text('#rfStatus')
    page.fill('#rfTitle', '自选题测试')
    click('rfSave')
    page.wait_for_selector('.pcPaper img')
    click('editCard')
    page.fill('#rfBody', '第一步为什么成立？')
    page.fill('#rfSolution', '自填解析')
    click('rfSave')
    click('pracReveal')
    assert '自填解析' in page.inner_text('.pcSolutions')
    click('pracRate', 1)
    click('pracBack')
    page.reload()
    click('practice')
    assert page.locator('.pcRow').count() == 31
    page.set_viewport_size({'width': 390, 'height': 844})
    click('pracOpen', 'calc-03')
    click('pracPen')
    page.wait_for_selector('#pcInk')
    click('map')
    click('personal')
    page.locator('.weakPoint').first.wait_for()
    page.locator('.pin').filter(has=page.locator('.weakPoint')).first.click()
    click('pracTopic')
    page.wait_for_selector('.pcPaper')
    page.goto(base + 'crop')
    crop()
    click('rfClose')
    assert not errors, errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:5205/')
    parser.add_argument('--channel', default='msedge')
    args = parser.parse_args()
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel=args.channel, headless=True)
        try:
            verify(browser.new_page(viewport={'width': 1300, 'height': 900}), args.url)
            print('Collection and practice checks passed.')
        finally:
            browser.close()
