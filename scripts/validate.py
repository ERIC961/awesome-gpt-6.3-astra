"""Offline validation for the catalog and local previews. Requires Python 3.10+."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / 'cases.schema.json').read_text(encoding='utf-8'))
BEIJING = timezone(timedelta(hours=8))
TYPES = {'string': str, 'null': type(None), 'integer': int, 'boolean': bool,
         'object': dict, 'array': list}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_fields(obj, rule, field='catalog'):
    """Check the small set of schema keywords used here, offline."""
    if '$ref' in rule:
        rule = SCHEMA['$defs'][rule['$ref'].split('/')[-1]]
    if 'enum' in rule:
        require(obj in rule['enum'], f'{field}: invalid choice')
        return
    kinds = rule['type']
    if isinstance(kinds, str):
        kinds = [kinds]
    require(type(obj) in [TYPES[k] for k in kinds], f'{field}: expected {kinds}')
    if isinstance(obj, dict):
        missing = set(rule['required']) - obj.keys()
        extra = obj.keys() - rule['properties'].keys()
        require(not missing and not extra, f'{field}: missing {missing}, unexpected {extra}')
        for k, v in obj.items():
            check_fields(v, rule['properties'][k], f'{field}.{k}')
    elif isinstance(obj, list):
        require(len(obj) >= rule.get('minItems', 0), f'{field}: empty list')
        for i, item in enumerate(obj):
            check_fields(item, rule['items'], f'{field}[{i}]')
        if rule.get('uniqueItems'):
            require(len(set(obj)) == len(obj), f'{field}: duplicate label')
    elif isinstance(obj, str):
        require(len(obj.strip()) >= rule.get('minLength', 0), f'{field}: empty string')
        if 'pattern' in rule:
            require(re.fullmatch(rule['pattern'], obj), f'{field}: invalid format')
        if rule.get('format') == 'date':
            require(date.fromisoformat(obj).isoformat() == obj, f'{field}: expected YYYY-MM-DD')
        if rule.get('pattern') == SCHEMA['$defs']['link']['pattern']:
            url = urlsplit(obj)
            require(url.hostname and '@' not in url.netloc and not any(ord(c) < 32 for c in obj) and
                    not any(c in obj for c in '\\\"\'\x00') and url.port in (None, 443),
                    f'{field}: invalid HTTPS link')
    elif type(obj) is int:
        require(obj >= rule['minimum'], f'{field}: below minimum')


def posted(post_id):
    # X Snowflake IDs encode UTC milliseconds since the Twitter epoch.
    ms = (int(post_id) >> 22) + 1288834974657
    return datetime.fromtimestamp(ms / 1000, BEIJING)


def validate(data, root=ROOT):
    check_fields(data, SCHEMA)
    rows = data['cases']
    require(data['total'] == len(rows), 'total must equal the number of cases')
    release = posted(data['releasePost'].rsplit('/', 1)[1])
    default_time = data['metricsFetchedAtBeijing']
    times = {default_time} | {c['metricsFetchedAtBeijing'] for c in rows if 'metricsFetchedAtBeijing' in c}
    snapshots = {t: datetime.strptime(t, '%Y-%m-%d %H:%M').replace(tzinfo=BEIJING) for t in times}
    ids, previews, featured_orders, slugs = set(), set(), set(), set()
    for c in rows:
        key = c['id']
        require(key not in ids, f'{key}: duplicate ID')
        ids.add(key)
        slug = c.get('slug', key)
        require(slug not in slugs and len(slug) <= 80, f'{key}: invalid or duplicate slug')
        slugs.add(slug)
        require(('titleZh' in c) == ('titleEn' in c), f'{key}: provide both titles')
        if 'video' in c:
            require(c['mediaType'] == '视频', f'{key}: video type mismatch')
        if 'comparison' in c:
            models = [r['model'].strip().lower() for r in c['comparison']]
            require(c['category'] == '对比' and len(set(models)) == len(models),
                    f'{key}: invalid comparison or duplicate model')
        require('comparisonSource' not in c or 'comparison' in c, f'{key}: comparison missing')
        expected = f"https://x.com/{c['authorUsername']}/status/{key}"
        require(c['url'] == expected, f'{key}: mismatched post URL')
        when = posted(key)
        require(c['createdAtBeijing'] == when.strftime('%Y-%m-%d %H:%M CST'), f'{key}: post time')
        require(c['isGrayTest'] == (when < release), f'{key}: inconsistent pre-release flag')
        snapshot = snapshots[c.get('metricsFetchedAtBeijing', default_time)]
        counts = [c[name] for name in ('likes', 'views', 'bookmarks', 'reposts')]
        if any(value is not None for value in counts):
            require(all(value is not None for value in counts), f'{key}: incomplete metrics')
            require(when.replace(second=0, microsecond=0) <= snapshot,
                    f'{key}: post newer than snapshot {snapshot}')
        for name in ('addedAt', 'verifiedAt'):
            if c.get(name):
                require(date.fromisoformat(c[name]) >= when.date(), f'{key}: {name} predates post')
        if any(c.get(k) for k in ('demoUrl', 'sourceCodeUrl', 'prompt', 'promptSource')):
            require(c.get('resourceSource'), f'{key}: missing resource attribution')
        path = c['preview']
        if 'featured' in c:
            order = c['featured']['order']
            require(path, f'{key}: featured project needs a cover')
            require(order not in featured_orders, f'{key}: duplicate featured order {order}')
            featured_orders.add(order)
        require(bool(path) == (c['previewRights'] != 'none'), f'{key}: preview rights mismatch')
        if c['previewRights'] == 'permitted':
            require(c.get('rightsSource'), f'{key}: missing permission reference')
        if path:
            require(path == f'media/{key}.jpg', f'{key}: mismatched preview')
            image = root / path
            require(image.is_file() and not image.is_symlink(), f'{key}: missing local image')
            raw = image.read_bytes()
            require(raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'), f'{key}: invalid JPEG')
            previews.add(path)
    unused = {p.relative_to(root).as_posix() for p in (root / 'media').glob('*.jpg')} - previews
    require(not unused, f'unreferenced images: {sorted(unused)}')


def duplicate_hints(rows):
    """Flag matching demo URLs without rejecting distinct releases of the same work."""
    seen = {}
    for c in rows:
        if c.get('demoUrl'):
            demo = c['demoUrl'].rstrip('/')
            if demo in seen:
                yield f"{c['id']} and {seen[demo]} use the same demo URL"
            seen[demo] = c['id']


def read_catalog():
    data = json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))
    validate(data)
    return data


if __name__ == '__main__':
    catalog = read_catalog()
    for hint in duplicate_hints(catalog['cases']):
        print(f'::warning::{hint}')
    print(f"OK: {catalog['total']} cases, {sum(c['isGrayTest'] for c in catalog['cases'])} pre-release")
