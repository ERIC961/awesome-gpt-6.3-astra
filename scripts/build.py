"""Generate the bilingual gallery and README files with the Python standard library."""
import argparse
from html import escape
import math
import re
from string import Template
from urllib.parse import quote

from validate import ROOT, SCHEMA, posted, read_catalog

REPO = 'https://github.com/ERIC961/awesome-gpt-6.3-astra'
BASE = 'https://eric961.github.io/awesome-gpt-6.3-astra/'
SUBMIT = REPO + '/issues/new?template=submit-case.yml'
CATEGORIES = SCHEMA['$defs']['case']['properties']['category']['enum']
ENGLISH = dict(zip(CATEGORIES, ['Games', '3D & animation', 'Video', 'Web', 'Design', 'Code', 'Comparisons'], strict=True))
SLUGS = dict(zip(CATEGORIES, ['games', '3d', 'video', 'web', 'design', 'code', 'compare'], strict=True))


def template(name):
    return (ROOT / 'templates' / name).read_text(encoding='utf-8')


CARD = Template(template('card.html'))


def icon(key):
    return f'<svg class="icon icon-{key}" aria-hidden="true"><use href="#i-{key}"/></svg>'


def link(url, text):
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{text} {icon("ext")}</a>'


def orbit():
    # Parametric rings form a tilted, twisted loop. Reuse one ellipse for all sections.
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -36 580 292" fill="none">',
             '<defs><ellipse id="r" rx="78" ry="46"/></defs>',
             '<g stroke="#a39182" stroke-width=".7" opacity=".7">',
             '<path d="M42 123H570M311 9V221" stroke-dasharray="2 5"/>',
             '<ellipse cx="316" cy="115" rx="260" ry="66" transform="rotate(-12 316 115)"/>',
             '</g><g stroke="#ef571e" stroke-width="1.05" transform="translate(310 115) rotate(-11)">']
    for n in range(112):
        t = 2 * math.pi * n / 112
        x, y = 150 * math.cos(t), 39 * math.sin(t)
        angle = 180 * math.sin(t + .4) / math.pi + 45 * math.cos(t * 2 + .4)
        lines.append(f'<use href="#r" transform="translate({x:.2f} {y:.2f}) rotate({angle:.2f})"/>')
    lines += ['</g><g fill="#ef571e"><circle cx="311" cy="115" r="5"/>',
              '<circle cx="65" cy="147" r="3"/><circle cx="531" cy="37" r="3"/>',
              '<path d="M107 27l2 8 8 2-8 2-2 8-2-8-8-2 8-2ZM511 175l2 9 9 2-9 2-2 9-2-9-9-2 9-2Z"/>',
              '</g></svg>']
    return '\n'.join(lines) + '\n'


def short(n, en):
    unit, suffix = (1000, 'k') if en else (10000, '万')
    if n < unit:
        return f'{n:,}'
    if en and n >= 1_000_000:
        unit, suffix = 1_000_000, 'M'
    return f'{n / unit:.1f}'.removesuffix('.0') + suffix


RESOURCES = [('video', '视频', 'Videos'), ('demoUrl', '在线体验', 'Demos'), ('prompt', '提示词', 'Prompts'), ('sourceCodeUrl', '源码', 'Code')]


def has_resource(c, key):
    return bool(c.get(key) or (key == 'prompt' and c.get('promptSource')))


def resource_filters(rows, en):
    buttons = []
    for key, zh, eng in RESOURCES:
        count = sum(has_resource(row, key) for row in rows)
        if count:
            buttons.append(f'<button data-resource="{key}" aria-pressed="false">'
                           f'{eng if en else zh} <span>{count}</span></button>')
    return ''.join(buttons)


CONTENT = Template(template('content.html'))
DETAIL = Template(template('detail.html'))
ICONS = template('icons.svg')
GLYPHS = {k: icon(k) for k in re.findall('id="i-([a-z]+)"', ICONS)}


def case_path(c, en):
    return f'cases/{c.get("slug", c["id"])}/' + ('en.html' if en else '')


def title(c, en):
    field = 'titleEn' if en else 'titleZh'
    return escape(c.get(field) or c.get('featured', {}).get(field) or c['summaryEn' if en else 'summaryZh'])


def cover(c, en, prefix='', lazy=False):
    if c['preview']:
        attrs = ' loading="lazy" decoding="async"' if lazy else ''
        return f'<img{attrs} src="{prefix}{c["preview"]}" alt="{title(c, en)}">'
    return (f'<span class="type-cover tone-{int(c["id"]) % 4}">'
            f'<img alt="" src="{prefix}assets/favicon.svg"><strong>{title(c, en)}</strong></span>')


def comparison(c, en):
    if not c.get('comparison'):
        return ''
    caption = 'Reported results · unverified' if en else '作者自述 · 未独立复现'
    if all('minutes' not in item and 'usdCents' not in item for item in c['comparison']):
        models = ' · '.join(f'<span data-model>{escape(item["model"])}</span>' for item in c['comparison'])
        return f'<p class="models">{models}</p>'
    headings = ['Model / tool', 'Time', 'Cost'] if en else ['模型或工具', '用时', '成本']
    head = ''.join(f'<th scope="col">{s}</th>' for s in headings)
    rows = []
    for entry in c['comparison']:
        model = escape(entry['model'])
        mins = str(entry['minutes']) + (' min' if en else ' 分钟') if 'minutes' in entry else '—'
        cost = f'${entry["usdCents"] / 100:.2f}' if 'usdCents' in entry else '—'
        rows.append(f'<tr><th scope="row" data-model>{model}</th><td>{mins}</td><td>{cost}</td></tr>')
    return (f'<table class="comparison"><caption>{caption}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')


def prompt_box(text, label, en):
    code = escape(text).replace('\r', '&#13;').replace('\n', '&#10;')
    return (f'<div class="prompt"><strong>{label}</strong><button class="copy">{icon("copy")}'
            f'{"Copy" if en else "复制"}</button><pre><code>{code}</code></pre></div>')


def badges(c, en):
    cat = escape(ENGLISH[c['category']] if en else c['category'])
    gray = ('Pre-release' if en else '灰测期') if c['isGrayTest'] else ''
    return cat, f'<span class="early">{gray}</span>' if gray else ''


def content(c, en, *, standalone=False, metric_time=None):
    def tr(zh, eng):
        return eng if en else zh

    cat, gray = badges(c, en)
    prefix = '../../' if standalone else ''
    visual = cover(c, en, prefix)
    video = c.get('video')
    if video:
        visual += (f'<button class="play" data-src="{escape(video["url"])}">{icon("play")}'
                   f'{tr("播放视频", "Play video")}</button>')
    actions, refs, prompts = [], [], []
    if c.get('demoUrl'):
        actions.append(link(c['demoUrl'], tr('在线体验', 'Try demo')))
    if c.get('sourceCodeUrl'):
        label = tr('源码包 ZIP', 'Source ZIP') if c['sourceCodeUrl'].endswith('.zip') else tr('源码', 'Source')
        actions.append(link(c['sourceCodeUrl'], label))
    actions.append(link(c['url'], tr('查看原帖', 'Original post')))
    path = case_path(c, en)
    if not standalone:
        actions.append(f'<a class="permalink" href="{path}">{tr("作品页", "Project page")} →</a>')
    actions.append(f'<button class="share" data-url="{BASE + path}">{icon("share")}{tr("复制链接", "Copy link")}</button>')
    if c.get('prompt'):
        prompts.append(prompt_box(c['prompt'], tr('原帖提示词 · 社区转引', 'Prompt · via community index'), en))
    if c.get('promptSource'):
        prompts.append(link(c['promptSource'], tr('查看作者的提示词帖', 'Prompt post by the creator')))
    if c.get('practice'):
        prompts.append(prompt_box(c['practice']['en' if en else 'zh'],
                                  tr('本站原创练习提示词', 'Practice prompt by this gallery'), en))
    if c.get('resourceSource'):
        refs.append(link(c['resourceSource'], tr('资源出处', 'Resource reference')))
    if video:
        refs.append(link(video['source'], tr('视频索引', 'Video reference')))
    if c.get('comparisonSource'):
        refs.append(link(c['comparisonSource'], tr('对比出处', 'Comparison reference')))
    if c.get('verifiedAt'):
        review = tr('原帖核对于 ', 'Post checked ') + c['verifiedAt']
    else:
        review = tr('原帖待核', 'Post unverified')
    if metric_time and c['likes'] is not None:
        refs.append(f'<p>{tr("互动数据采集于", "Metrics as of")} {escape(metric_time)} UTC+8</p>')
    tags = ' · '.join(map(escape, c.get('tools', []) + c.get('tags', [])))
    credit = '@' + c['authorUsername']
    if c['authorName'].casefold() != c['authorUsername'].casefold():
        credit = escape(c['authorName']) + ' · ' + credit
    result = CONTENT.substitute(
        visual=visual, heading='h1' if standalone else 'h2', title=title(c, en),
        cat=cat, gray=gray, review=f'<span class="review">{review}</span>',
        date=c['createdAtBeijing'][:-4], author=credit,
        summary=escape(c['summaryEn' if en else 'summaryZh']),
        labels=f'<p class="labels">{tags}</p>' if tags else '',
        actions=''.join(actions), comparison=comparison(c, en),
        prompts=''.join(prompts), references=''.join(refs)).strip()
    return re.sub(r'(?m)^ +$', '', result)


def render_card(c, en, *, metric_time=None):
    cat, gray = badges(c, en)
    models = [m['model'] for m in c.get('comparison', [])]
    search = ' '.join([c['summaryZh'], c['summaryEn'], c['authorName'], '@' + c['authorUsername'],
                       c['category'], ENGLISH[c['category']], *c.get('tools', []), *c.get('tags', []),
                       *models, c.get('titleZh',''), c.get('titleEn',''),
                       c.get('featured', {}).get('titleZh',''), c.get('featured', {}).get('titleEn','')])
    date = c['createdAtBeijing'][:-4]
    flags, counts = [], []
    video_attr = ''
    if c.get('video'):
        m, s = divmod(c['video']['seconds'], 60)
        flags.append(f'{icon("play")}{m}:{s:02d}')
        video_attr = f' data-video="{escape(c["video"]["url"])}"'
    for key, zh, eng in RESOURCES[1:]:
        if has_resource(c, key):
            flags.append(eng if en else zh)
    for field, glyph, label in [('likes', 'heart', 'likes' if en else '赞'),
                                ('views', 'chart', 'views' if en else '次浏览')]:
        n = c[field]
        if n is not None:
            counts.append(f'<span role="img" aria-label="{n} {label}">{icon(glyph)}{short(n, en)}</span>')
    if not counts:
        counts.append('<span>' + ('Link only' if en else '仅链接') + '</span>')
    card = CARD.substitute(
        id=c['id'], category=c['category'], likes=c['likes'] if c['likes'] is not None else -1,
        views=c['views'] if c['views'] is not None else -1, added=c['addedAt'],
        available=' '.join(k for k, _, _ in RESOURCES if has_resource(c, k)),
        text=escape(search), author=c['authorUsername'], title=title(c, en), path=case_path(c, en),
        video=video_attr, image=cover(c, en, lazy=True), view='Details' if en else '查看详情',
        save='Save' if en else '收藏', flags='<span class="flag">' + ' · '.join(flags) + '</span>' if flags else '',
        gray=gray, cat=cat, url=c['url'], summary=escape(c['summaryEn' if en else 'summaryZh']),
        counts=''.join(counts), date=date, day=date[:10], iso=date.replace(' ', 'T') + '+08:00',
        detail=content(c, en, metric_time=metric_time), **GLYPHS).rstrip()
    return re.sub(r'(?m)^ +$', '', card)


def project(c, rows, en):
    def score(item):
        common = set(item.get('tools', [])) & set(c.get('tools', []))
        return (item['category'] == c['category'], len(common), bool(item['preview']), item['likes'] or 0)

    others = sorted((x for x in rows if x['id'] != c['id']), key=score, reverse=True)[:3]
    related = ''.join(f'<a href="../../{case_path(x, en)}">{cover(x, en, "../../", True)}'
                      f'<strong>{title(x, en)}</strong></a>' for x in others)
    return DETAIL.substitute(
        lang='en' if en else 'zh-CN', title=title(c, en),
        summary=escape(c['summaryEn' if en else 'summaryZh']), repo=REPO,
        canonical=BASE + case_path(c, en), zh=BASE + case_path(c, False), english=BASE + case_path(c, True),
        poster=BASE + (c['preview'] or 'assets/share.png'), icons=ICONS,
        home='../../en.html' if en else '../../', alternate='./' if en else 'en.html',
        otherlang='zh-CN' if en else 'en', other='中文' if en else 'EN',
        theme='Toggle theme' if en else '切换明暗主题', browse='Back to gallery' if en else '返回画廊',
        content=content(c, en, standalone=True), related=related, more='Related projects' if en else '相关作品',
        notice='Unofficial collection. Media belong to their owners.' if en else '社区整理，非官方项目。媒体归各自权利人所有。',
        feedback='Feedback' if en else '反馈', rights='Credits & rights' if en else '署名与版权', **GLYPHS)


def gallery(data, en):
    rows = data['cases']
    total = len(rows)
    authors = len({c['authorUsername'].lower() for c in rows})
    tabs = []
    for cat in ['全部', *CATEGORIES]:
        name = ('All' if cat == '全部' else ENGLISH[cat]) if en else cat
        active = str(cat == '全部').lower()
        slug = SLUGS.get(cat, 'all')
        tabs.append(f'<button data-cat="{cat}" data-slug="{slug}" aria-pressed="{active}">{escape(name)}</button>')
    options = [('likes', 'Most liked', '最多点赞'), ('views', 'Most viewed', '最多浏览'),
               ('time', 'Newest posts', '最新发布'), ('added', 'Recently added', '最新收录')]
    subtitle = (f'{total} projects from {authors} X accounts across {len(CATEGORIES)} categories.'
                if en else f'精选自 X 上 {authors} 个账号的 {total} 件作品，涵盖 {len(CATEGORIES)} 个分类。')
    default_time = data['metricsFetchedAtBeijing']
    times = {c.get('metricsFetchedAtBeijing', default_time) for c in rows if c['likes'] is not None} or {default_time}
    mixed = len(times) > 1
    stamp = f'{min(times)} – {max(times)}' if mixed else min(times)
    cards = [
        render_card(c, en, metric_time=c.get('metricsFetchedAtBeijing', default_time) if mixed else None)
        for c in sorted(rows, key=lambda x: (x['likes'] is None, -(x['likes'] or 0)))
    ]
    models = sorted({entry['model'] for r in rows for entry in r.get('comparison', [])})
    return Template(template('page.html')).substitute(
        lang='en' if en else 'zh-CN', title='Project gallery' if en else '作品画廊',
        description=('Explore games, 3D scenes, films and interfaces made with GPT-6.3 Astra. '
                     if en else '探索用 GPT-6.3 Astra 创作的游戏、3D 场景、短片和网页。') + subtitle,
        base=BASE, canonical=BASE + ('en.html' if en else ''), repo=REPO, submit=SUBMIT,
        icons=ICONS, home='en.html' if en else 'index.html', alternate='index.html' if en else 'en.html',
        otherlang='zh-CN' if en else 'en', other='中文' if en else 'EN',
        theme='Toggle theme' if en else '切换明暗主题', contribute='Submit' if en else '提交案例',
        subtitle=subtitle, categories='Categories' if en else '分类', tabs=''.join(tabs),
        placeholder='Search gallery' if en else '搜索作品或作者',
        order='Sort by' if en else '排序方式',
        options=''.join(f'<option value="{key}">{eng if en else zh}</option>' for key, eng, zh in options),
        filters=resource_filters(rows, en), resourceLabel='Resources' if en else '资源筛选',
        saved='Saved only' if en else '只看收藏', total=total, works='projects' if en else '件作品',
        clear='Reset' if en else '重置', snapshot='Metrics' if en else '互动数据',
        hover='Hover preview' if en else '悬停预览', pair='Compare videos' if en else '视频对照',
        cancel='Cancel' if en else '取消', models='Model or tool' if en else '模型或工具',
        allmodels='All' if en else '全部', modelOptions=''.join(f'<option>{escape(m)}</option>' for m in models),
        claims='Creator reports only. Conditions vary.' if en else '数据来自作者分享，各次实验条件可能不同。',
        stamp=stamp, cards='\n'.join(cards),
        empty='No matching projects.' if en else '没有符合条件的作品。',
        nojs='Enable JavaScript for filters and playback.' if en else '启用 JavaScript 可使用筛选和播放功能。',
        notice=('Unofficial collection. Covers belong to their rights holders.' if en else '社区整理，非官方项目。封面归各自权利人所有。'),
        release=data['releasePost'], cutoff='Release post' if en else '发布帖',
        feedback='Feedback' if en else '反馈', rights='Credits & rights' if en else '署名与版权',
        dismiss='Close' if en else '关闭', **GLYPHS)


def featured_grid(rows, en):
    picks = sorted((c for c in rows if 'featured' in c), key=lambda c: c['featured']['order'])
    if not picks:
        return ''
    heading = 'Featured projects' if en else '精选作品'
    demo = 'Try demo' if en else '在线体验'
    lines = [f'## {heading}', '', '<table>']
    for i in range(0, len(picks), 2):
        lines.append('  <tr>')
        for c in picks[i:i + 2]:
            title = escape(c['featured']['titleEn' if en else 'titleZh'])
            detail_url = BASE + case_path(c, en)
            post = escape(c['url'])
            credit = f'<a href="{post}">@{escape(c["authorUsername"])}</a>'
            if c.get('demoUrl'):
                credit += f' · <a href="{escape(c["demoUrl"])}">{demo}&nbsp;↗</a>'
            lines.extend([
                '    <td width="50%" valign="top">',
                f'      <a href="{detail_url}"><img src="{escape(c["preview"])}" width="100%" alt="{title}"></a><br>',
                f'      <strong>{title}</strong><br>',
                f'      <sub>{credit}</sub>',
                '    </td>',
            ])
        lines.append('  </tr>')
    lines.append('</table>')
    return '\n'.join(lines)


def readme(data, en):
    rows = data['cases']
    gallery_url = BASE + ('en.html' if en else '')
    name = 'README.en.md' if en else 'README.md'
    repo_slug = REPO.removeprefix('https://github.com/')
    chart_repo = quote(repo_slug.lower(), safe='')
    return Template(template(name)).substitute(
        gallery=gallery_url, submit=SUBMIT, repo=REPO,
        featured=featured_grid(rows, en),
        videos=sum(has_resource(r, 'video') for r in rows),
        demos=sum(has_resource(r, 'demoUrl') for r in rows),
        sources=sum(has_resource(r, 'sourceCodeUrl') for r in rows),
        count=len(rows), authors=len({c['authorUsername'].lower() for c in rows}),
        kinds=len(CATEGORIES),
        star_history=f'https://www.star-history.com/#{repo_slug}&Date',
        star_history_svg=f'https://api.star-history.com/svg?repos={chart_repo}&type=date',
        release=data['releasePost'], cutoff=posted(data['releasePost'].split('/')[-1]).strftime('%Y-%m-%d %H:%M:%S'))


def outputs(data):
    files = {'index.html': gallery(data, False), 'en.html': gallery(data, True),
             'README.md': readme(data, False), 'README.en.md': readme(data, True),
             'assets/orbit.svg': orbit()}
    urls = [BASE, BASE + 'en.html']
    for c in data['cases']:
        for en in (False, True):
            path = case_path(c, en)
            files[path if en else path + 'index.html'] = project(c, data['cases'], en)
            urls.append(BASE + path)
    entries = ''.join(f'  <url><loc>{url}</loc></url>\n' for url in urls)
    files['sitemap.xml'] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            + entries + '</urlset>\n')
    dates = {}
    for row in data['cases']:
        dates.setdefault(row['addedAt'], []).append(row)
    lines = ['# 收录记录 · Catalog history', '', '按北京时间收录日期统计当前可见的作品与资源。'
             ' Counts reflect the current catalog grouped by date added (UTC+8).', '',
             '| 日期 · Date | 作品 · Projects | 视频 · Videos | 体验 · Demos | 提示词 · Prompts | 源码 · Code |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for day, rows in sorted(dates.items(), reverse=True):
        counts = [len(rows), *(sum(has_resource(c, key) for c in rows) for key, _, _ in RESOURCES)]
        lines.append(f'| {day} | ' + ' | '.join(map(str, counts)) + ' |')
    files['CHANGELOG.md'] = '\n'.join(lines) + '\n'
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail on stale output without writing')
    args = parser.parse_args()
    files = outputs(read_catalog())
    outdated = []
    for name, content in files.items():
        path = ROOT / name
        raw = content.encode('utf-8')
        if path.exists() and path.read_bytes() == raw:
            continue
        outdated.append(name)
        if not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    # Only clean obsolete generated pages. Keep unrelated hand-written files intact.
    for path in (ROOT / 'cases').glob('*/*.html'):
        name = path.relative_to(ROOT).as_posix()
        if name not in files and path.name in ('index.html', 'en.html') and not path.parent.is_symlink():
            if path.read_bytes().startswith(b'<!doctype html>\n<!-- Generated by scripts/build.py. -->'):
                outdated.append(name)
                if not args.check:
                    path.unlink()
    if outdated and args.check:
        raise SystemExit('Run python3 scripts/build.py to update: ' + ', '.join(outdated[:8]))
    print(f'Checked {len(files)} files, updated {len(outdated)}.')


if __name__ == '__main__':
    main()
