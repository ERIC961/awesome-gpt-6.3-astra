"""Check reviewed resource hosts from main. Never run this on untrusted PRs."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from ipaddress import ip_address
from http.client import HTTPException
import os
from pathlib import Path
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from validate import BEIJING, ROOT, read_catalog

HOSTS = set((ROOT / '.github/resource-hosts.txt').read_text(encoding='utf-8').split())


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def permitted(url):
    target = urlsplit(url)
    return (target.scheme == 'https' and target.netloc in HOSTS
            and not any(ord(c) < 33 or c == '\\' for c in url))


def check(url, kind):
    """Request just a range. Redirection and login challenges need a human review."""
    if not permitted(url):
        return 'unlisted'
    try:
        addresses = socket.getaddrinfo(urlsplit(url).hostname, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ip_address(a[4][0]).is_global for a in addresses):
            return 'restricted'
        headers = {'User-Agent': 'Awesome-Astra link checker', 'Range': 'bytes=0-255'}
        with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=10) as response:
            if response.status not in (200, 206):
                return 'review'
            media = response.headers.get_content_type()
            if kind == 'video' and media != 'video/mp4':
                return 'review'
            if url.endswith('.zip') and media == 'text/html':
                return 'review'
            return 'ok' if response.read(1) else 'empty'
    except HTTPError as exc:
        exc.close()
        if exc.code in (404, 410):
            return 'missing'
        if exc.code in (401, 403, 429, 451):
            return 'restricted'
        return 'redirect' if 300 <= exc.code < 400 else 'review'
    except (URLError, OSError, ValueError, HTTPException):
        return 'unreachable'


def check_group(group):
    results = []
    for entry in group:
        if results:
            time.sleep(0.65)
        results.append((*entry, check(entry[2], entry[1])))
    return results


def scan(rows):
    groups = {}
    for row in rows:
        for kind in ('demoUrl', 'sourceCodeUrl', 'video'):
            item = row.get(kind)
            if item:
                url = item['url'] if kind == 'video' else item
                groups.setdefault(urlsplit(url).hostname, []).append((row['id'], kind, url))
    with ThreadPoolExecutor(max_workers=4) as executor:
        return [r for group in executor.map(check_group, groups.values()) for r in group]


def main():
    results = scan(read_catalog()['cases'])
    stamp = datetime.now(BEIJING).strftime('%Y-%m-%d %H:%M UTC+8')
    counts = Counter(row[3] for row in results)
    report = [f'## Resource checks · {stamp}', '',
              ' · '.join(f'{key} {value}' for key, value in sorted(counts.items())),
              '', '| Post ID | Resource | Status |', '| --- | --- | --- |']
    for post_id, kind, _, status in results:
        report.append(f'| {post_id} | {kind} | {status} |')
        if status != 'ok':
            print(f'::warning::{post_id} {kind} {status}')
    output = '\n'.join(report) + '\n'
    print(output)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a', encoding='utf-8') as f:
            f.write(output)
    if counts['missing']:
        raise SystemExit('Check 404/410 responses before removing a link.')


if __name__ == '__main__':
    main()
