import argparse
import json
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def check(path, jobs, send):
    def save():
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(sorted(seen)), encoding='utf8')
        tmp.replace(path)

    if not path.exists():
        seen = {j['id'] for j in jobs}
        save()
        print(f'Baseline saved: {len(seen)} listings. No messages sent.')
        return
    seen = set(json.loads(path.read_text(encoding='utf8')))
    for job in jobs:
        if job['id'] not in seen:
            send(job)
            seen.add(job['id'])
            save()

FEEDS = {'Internship': 'Summer2027-Internships', 'New Grad': 'New-Grad-Positions'}


def select(rows, kind):
    return [dict(j, kind=kind) for j in rows if j['active'] and j['is_visible']
            and j['url'].startswith(('https://', 'http://'))]


STATES = set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split())


def us_location(value):
    place = value.strip().upper()
    if place in {'NYC', 'SF', 'SAN FRANCISCO BAY AREA', 'NEW YORK CITY', 'WASHINGTON DC'}:
        return True
    if re.search(r'(?:^|, |REMOTE IN |REMOTE - |REMOTE \()(?:USA|US|UNITED STATES(?: OF AMERICA)?|U\.S\.)\)?$', place):
        return True
    return place.rsplit(',', 1)[-1].strip() in STATES and ',' in place


def eligible(jobs):
    selected = []
    for job in jobs:
        status = str(job.get('sponsorship') or '').strip().casefold()
        if status in {'', 'other', 'unknown', 'unspecified', 'not specified'}:
            job = dict(job, sponsorship='Sponsorship not specified')
        elif status not in {'offers sponsorship', 'open to sponsorship'}:
            continue
        locations = [v for v in job.get('locations') or [] if us_location(v)]
        if locations:
            selected.append(dict(job, locations=locations))
    return selected


def fetch(kind):
    url = f'https://raw.githubusercontent.com/SimplifyJobs/{FEEDS[kind]}/dev/.github/scripts/listings.json'
    with urlopen(url, timeout=45) as response:
        jobs = select(json.load(response), kind)
    if not jobs:
        raise ValueError('Empty feed')
    return sorted(eligible(jobs), key=lambda j: j['date_posted'])

def request(hook, job):
    kind = job['kind']
    locations = ', '.join(job['locations']) or 'Location not listed'
    embed = {
        'title': f"[{kind}] {job['company_name']} - {job['title']}"[:256],
        'url': job['url'],
        'description': f"{locations[:700]} | {job.get('sponsorship', 'Unverified')}\n{job['category']} | Posted <t:{job['date_posted']}:R>",
        'color': 0x29B68B if kind == 'Internship' else 0x5865F2,
        'footer': {'text': 'Source: SimplifyJobs | Click title to apply'},
    }
    payload = {'embeds': [embed], 'allowed_mentions': {'parse': []}}
    return Request(hook + '?wait=true', json.dumps(payload).encode(),
                   {'Content-Type': 'application/json', 'User-Agent': 'JobAlerts/1.0'})

def deliver(hook, job):
    with urlopen(request(hook, job), timeout=30) as response:
        if not json.load(response).get('id'):
            raise ValueError('No message ID')
    print('Delivered:', job['id'], flush=True)
    time.sleep(2)


def cycle(hook, grad=None):
    success = True
    for kind, repo in FEEDS.items():
        try:
            jobs = fetch(kind)
            print(f'{kind}: {len(jobs)} eligible US listings', flush=True)
            if hook:
                destination = hook if kind == 'Internship' else grad
                if not destination:
                    print(f'{kind}: waiting for channel configuration')
                    continue
                check(ROOT / (repo + '.seen.json'), jobs, lambda job: deliver(destination, job))
            else:
                for j in jobs[-3:][::-1]:
                    print(f"  {j['company_name']} - {j['title']}")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            success = False
            print(f"{kind} failed: {type(exc).__name__} {getattr(exc, 'code', '')}. Check connection, feed and webhook.", flush=True)
    return success


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--watch', action='store_true', help='Send new listings every 15 minutes')
    parser.add_argument('--once', action='store_true', help='Run a single hosted check')
    args = parser.parse_args()
    grad = os.getenv('DISCORD_WEBHOOK_NEWGRAD', '').strip()
    if grad and not re.fullmatch(r'https://discord\.com/api/webhooks/[0-9]+/[\w.-]+', grad):
        raise SystemExit('Invalid new-grad webhook')
    if args.once:
        hook = os.getenv('DISCORD_WEBHOOK_URL', '').strip()
        if not hook:
            raise SystemExit('Missing Discord secret')
        if not re.fullmatch(r'https://discord\.com/api/webhooks/[0-9]+/[\w.-]+', hook):
            raise SystemExit('Invalid Discord secret')
        raise SystemExit(0 if cycle(hook, grad) else 1)
    if not args.watch:
        raise SystemExit(0 if cycle(None) else 1)
    hook = os.getenv('DISCORD_WEBHOOK_URL', '').strip()
    secret = ROOT / 'webhook.txt'
    if not hook and secret.exists():
        hook = secret.read_text(encoding='utf-8-sig').strip()
    if not re.fullmatch(r'https://discord\.com/api/webhooks/[0-9]+/[\w.-]+', hook):
        raise SystemExit('Save your Discord webhook URL in webhook.txt first.')
    while True:
        cycle(hook, grad)
        time.sleep(900)