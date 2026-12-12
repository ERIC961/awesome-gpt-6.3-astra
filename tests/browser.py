"""Optional end-to-end checks. Uses a private loopback server and Playwright Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from shutil import which
from threading import Thread

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ROWS = json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))['cases']


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page, url, english):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.goto(url + ('en.html' if english else ''))
    expect(page.locator('html')).to_have_attribute('lang', 'en' if english else 'zh-CN')
    cards = page.locator('article:visible')

    def ids():
        return cards.evaluate_all('xs => xs.map(el => el.dataset.time)')

    expect(cards).to_have_count(len(ROWS))
    images = page.locator('.zoom img')
    images.evaluate_all('xs => Promise.all(xs.map(i => {i.loading = "eager"; return i.decode()}))')
    for width in (320, 375, 390, 640, 768, 1024, 1101, 1440):
        page.set_viewport_size(dict(width=width, height=850))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
        assert page.locator('#q').bounding_box()['width'] >= 80, width
        if width <= 640:
            assert page.locator('.toolbar').bounding_box()['height'] < 110
    for button in page.locator('[data-resource]').all():
        key = button.get_attribute('data-resource')
        button.click()
        assert sorted(ids()) == sorted(c['id'] for c in ROWS if c.get(key) or (key == 'prompt' and c.get('promptSource')))
        button.click()
    tabs = page.locator('.tabs button')
    for tab in tabs.all()[1:]:
        category = tab.get_attribute('data-cat')
        tab.click()
        assert sorted(ids()) == sorted(c['id'] for c in ROWS if c['category'] == category)
    tabs.first.click()
    handle = ROWS[0]['authorUsername']
    page.fill('#q', '@' + handle.upper())
    assert ROWS[0]['id'] in ids()
    for row in ROWS:
        if 'featured' in row:
            for title in ('titleZh', 'titleEn'):
                page.fill('#q', row['featured'][title])
                assert row['id'] in ids(), row['featured'][title]
    page.fill('#q', 'NO_SUCH_PROJECT_xyz')
    expect(cards).to_have_count(0)
    expect(page.locator('#empty')).to_be_visible()
    page.click('#reset')
    popular = sorted(ROWS, key=lambda c: (c['likes'] is None, -(c['likes'] or 0)))
    for mode, key in [('views', 'views'), ('time', 'id'), ('added', 'addedAt'), ('likes', 'likes')]:
        page.select_option('#sort', mode)
        if mode == 'added':
            expected = sorted(popular, key=lambda c: (c[key], c['id']), reverse=True)
        else:
            expected = sorted(popular, key=lambda c: c[key] if c[key] is not None else -1, reverse=True)
        assert ids() == [c['id'] for c in expected], mode
        stamp = cards.first.locator('time').get_attribute('datetime')
        if mode == 'added':
            assert stamp == expected[0]['addedAt']
        else:
            assert stamp.endswith('+08:00')

    page.set_viewport_size(dict(width=390, height=844))
    other = page.context.new_page()
    other.goto(url + ('' if english else 'en.html'))
    cards.first.locator('.save').click()
    expect(other.locator('#count')).to_have_text('1')
    page.click('#saved')
    expect(cards).to_have_count(1)
    if len(ROWS) > 1:
        second = other.locator('article .save').nth(1)
        second.click()
        expect(cards).to_have_count(2)
        second.click()
        expect(cards).to_have_count(1)
    other.close()
    page.click('#theme')
    theme = page.locator('html').get_attribute('data-theme')
    page.reload()
    expect(cards).to_have_count(1)
    expect(page.locator('html')).to_have_attribute('data-theme', theme)
    cards.first.locator('.summary').click()
    expect(page.locator('dialog')).to_be_visible()
    expect(page.locator('#detail-title')).to_have_text(popular[0]['titleEn' if english else 'titleZh'])
    page.keyboard.press('Escape')
    cards.first.locator('.save').click()
    expect(cards).to_have_count(0)
    page.click('#reset')
    for c in ROWS:
        if not any(c.get(k) for k in ('prompt', 'demoUrl', 'sourceCodeUrl')):
            continue
        page.locator('#post-' + c['id'] + ' .zoom').click()
        expect(page.locator('dialog')).to_be_visible()
        if c.get('prompt'):
            expect(page.locator('dialog pre')).to_have_text(c['prompt'])
            page.click('.copy')
            assert page.evaluate('navigator.clipboard.readText()') == c['prompt']
        links = page.locator('dialog a').evaluate_all('xs => xs.map(a => a.getAttribute("href"))')
        for key in ('url', 'demoUrl', 'sourceCodeUrl', 'resourceSource'):
            if c.get(key):
                assert c[key] in links
        page.click('dialog .close')
    tabs.nth(1).click()
    selected = ids()
    page.click('#language')
    expect(page.locator('html')).to_have_attribute('lang', 'zh-CN' if english else 'en')
    assert ids() == selected
    assert not errors, errors
    print('Passed', 'English' if english else 'Chinese', len(ROWS), 'cards, filters, sort, dialogs, state and responsive layout')


def exercise_media(page, url):
    """Use a locally generated clip. No X request leaves this browser context."""
    calls, errors = [], []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    clip = page.evaluate("""async () => {
      const canvas = document.createElement('canvas');
      canvas.width = 120;
      canvas.height = 90;
      const ctx = canvas.getContext('2d');
      const stream = canvas.captureStream(12);
      const rec = new MediaRecorder(stream, {mimeType: 'video/webm'});
      const done = new Promise(r => rec.ondataavailable = async e =>
        r(Array.from(new Uint8Array(await e.data.arrayBuffer()))));
      rec.start();
      for (let frame = 0; frame < 12; frame++) {
        ctx.fillStyle = frame % 2 ? 'navy' : 'orange';
        ctx.fillRect(0, 0, 120, 90);
        await new Promise(requestAnimationFrame);
      }
      rec.stop();
      stream.getTracks().forEach(track => track.stop());
      return done;
    }""")
    assert clip

    def mock_video(route):
        calls.append(route.request.url)
        route.fulfill(content_type='video/webm', body=bytes(clip))

    pattern = 'https://video.twimg.com/**'
    page.route(pattern, mock_video)
    page.goto(url)
    videos = page.locator('article[data-video]:visible')
    if videos.count() < 2:
        return
    assert not calls
    page.check('#preview')
    videos.first.locator('.zoom').hover()
    expect(page.locator('.zoom video.ready')).to_have_count(1)
    page.mouse.move(0, 0)
    expect(page.locator('.zoom video')).to_have_count(0)
    page.uncheck('#preview')
    page.click('#pair')
    videos.first.locator('.zoom').click()
    videos.nth(1).locator('.zoom').click()
    expect(page.locator('.panels section')).to_have_count(2)
    page.click('.paired #detail > button')
    expect(page.locator('dialog video')).to_have_count(2)
    page.wait_for_function('Array.from(document.querySelectorAll("dialog video")).every(v => v.readyState >= 2 && v.muted)')
    page.keyboard.press('Escape')
    expect(page.locator('dialog video')).to_have_count(0)
    page.click('#reset')
    page.click('[data-slug="compare"]')
    if page.locator('#model option').count() > 1:
        selected = page.locator('#model option').last.text_content()
        page.select_option('#model', label=selected)
        expected = sorted(r['id'] for r in ROWS if any(m['model'] == selected for m in r.get('comparison', [])))
        page.reload()
        assert sorted(page.locator('article:visible').evaluate_all('xs => xs.map(el => el.dataset.time)')) == expected
    page.click('#reset')
    videos.first.locator('.summary').click()
    page.click('dialog .share')
    share = page.evaluate('navigator.clipboard.readText()')
    target = page.locator('dialog .permalink').get_attribute('href')
    assert share.endswith('/' + target)
    page.click('dialog .permalink')
    expect(page.locator('.focus h1')).to_be_visible()
    for width in (320, 390, 768, 1200):
        page.set_viewport_size(dict(width=width, height=740))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('.play')
    page.wait_for_function('document.querySelector("video")?.readyState >= 2')
    page.click('nav [lang="en"]')
    expect(page.locator('html')).to_have_attribute('lang', 'en')
    page.unroute(pattern)
    page.route(pattern, lambda route: route.fulfill(status=404))
    page.click('.play')
    expect(page.locator('a.play')).to_have_attribute('href', page.locator('.links a[href^="https://x.com/"]').get_attribute('href'))
    assert not errors, errors
    print('Passed media, dual playback, failure fallback, model filtering, sharing and detail pages')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=ROOT)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=which('chromium'))
            for language in (False, True):
                ctx = browser.new_context(permissions=['clipboard-read', 'clipboard-write'])
                exercise(ctx.new_page(), f'http://127.0.0.1:{server.server_port}/', language)
                ctx.close()
            ctx = browser.new_context(permissions=['clipboard-read', 'clipboard-write'])
            exercise_media(ctx.new_page(), f'http://127.0.0.1:{server.server_port}/')
            ctx.close()
            browser.close()
        server.shutdown()
