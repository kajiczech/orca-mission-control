#!/usr/bin/env python3
"""The real dashboard page on an invented shop, for the pictures in orca/media (lossless WebP).
Usage: python3 bin/testing/listing.py [--port 8797]
Pages: / (the dashboard), /plan (a plan) and /cover (the cover, 1600 x 1000). Nothing here reads a home or writes."""
import argparse
import hashlib
import html
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BIN = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, BIN)
from lib import config, phases  # noqa: E402

STEPS = [step.name for step in config.DEFAULT_STEPS]
SIDES = {'SIGNOFF': 'SIGNOFF_OWNER'}
SCRIPTS = {'/vendor/marked.js', *(f'/ui/{name}' for name in os.listdir(os.path.join(BIN, 'ui')))}
TYPES = {'.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png'}


def ago(**delta):
    return datetime.now(timezone.utc) - timedelta(**delta)


def local(**delta):
    return (datetime.now() - timedelta(**delta)).strftime('%Y-%m-%d %H:%M')


def item(name, key, step, waiting, latest, **more):
    """A board row in the shape of /api. Every step before the current one has passed."""
    side = SIDES.get(step)
    gates = {done: {'fails': 0, 'last': 'PASS', 'round': 1, 'time': local(hours=5)} for done in STEPS[:STEPS.index(step)]}
    return {'Item': name, 'Issues': key, 'PR': '', 'Phase': step, 'Waiting for': waiting, 'Last event': latest,
            '_path': f'/work/{name}', '_phase': {'phase': step, 'index': STEPS.index(step), 'side': side, 'unknown': None},
            '_gates': gates, '_plans': [f'{name}-plan.md'], '_shots': [], '_human': None, '_cost': None,
            '_latest': {'at': local(minutes=4), 'text': latest}, **more}


def agent(name, title):
    return {'item': name, 'title': f'{name}: {title}', 'tab': f'term-{name}', 'live': 'live', 'idle': False, 'workspace': name}


def sha(number):
    return hashlib.sha1(str(number).encode()).hexdigest()


def pull(number, title, **more):
    return {'number': number, 'title': title, 'state': 'OPEN', 'isInMergeQueue': False, 'reviewDecision': '',
            'checks': 'SUCCESS', **more}


def issue(number, title, state):
    return {'key': f'SHOP-{number}', 'title': title, 'state': state, 'url': f'https://example.com/SHOP-{number}'}


def project(name, title, items=(), **more):
    return {'id': name, 'name': title, 'repo': 'shop', 'tracker_url': 'https://example.com/tracker', 'tracker_project': title,
            'issues': [], 'workers': [], 'prs': [], 'items': list(items), 'log': [], 'show_tab': True,
            'active_count': len(items), **more}


def need(project_id, name, phase, text, **more):
    key = f'{project_id}:{name}'
    return {'id': key, 'ids': [key], 'kind': 'phase', 'text': text, 'project': project_id, 'item': name, 'link': None,
            'test': False, 'extra': [], 'phase': phase, 'agent': f'term-{name}', 'revision': '1',
            'project_name': 'Checkout', 'path': f'/work/{name}', **more}


def checkout():
    items = [
        item('cart-preview', 'SHOP-41', 'MANUAL_TEST', '', 'Testing the cart in the browser: 5 of 7 checks pass so far.', _shot_run='run-2',
             _shots=['01-cart-preview.png', '02-saved-address.png', '03-item-removed.png', '04-empty-cart.png', '05-order-placed.png']),
        item('gift-cards', 'SHOP-44', 'SIGNOFF', 'you: sign off the plan', 'Plan reviewed. One decision is yours.'),
        item('discount-codes', 'SHOP-38', 'BUILDING', 'the build agent', 'Totals and rounding done. Now the error messages.'),
        item('price-rounding', 'SHOP-36', 'SHEPHERD', 'CI and review', 'Pushed. Fixing one comment from the review.', PR='#128'),
    ]
    return project('CHECKOUT', 'Checkout', items,
                   workers=[agent('cart-preview', 'manual test'), agent('gift-cards', 'design'),
                            agent('discount-codes', 'build'), agent('price-rounding', 'pull request')],
                   prs=[pull(128, 'fix: round prices once, at the end [SHOP-36]', checks='PENDING')],
                   issues=[issue(41, 'Preview the cart before checkout', 'IN_PROGRESS'),
                           issue(44, 'Sell and redeem gift cards', 'IN_PROGRESS'),
                           issue(38, 'Discount codes at checkout', 'IN_PROGRESS'),
                           issue(36, 'Round prices once, at the end', 'IN_REVIEW')])


GUIDE = '''# Review
Test here: http://localhost:3001/search

## What the PR changes
- Search results can be filtered by **size**, **color** and **price**.
- The filters are part of the page address, so a filtered search can be shared.
- One new index on products. No data changes.

## My take
Good to merge. I tried 14 filter combinations in the browser, and all of them gave the right products.
One small point: `web/search/filters.ts:52` reads the price range twice.
'''


def reviews():
    def file(path, add, removed):
        return {'path': path, 'add': add, 'del': removed}
    first = item('review-131', 'SHOP-29', 'DONE', '', '', PR='#131', Ports='port 3001', _plans=[], _path='/work/review-131',
                 _shots=['01-size-and-price.png', '02-by-color.png', '03-no-results.png'], _shot_run='run-1',
                 _human={'url': 'http://localhost:3001/search', 'up': True, 'file': ''},
                 _review={'number': 131, 'title': 'Filter search results by size, color and price', 'author': 'sam',
                          'branch': 'sam/search-filters', 'additions': 214, 'deletions': 37, 'head': 'a' * 40, 'guide': GUIDE,
                          'files': [file('web/search/filters.ts', 96, 12), file('web/search/results.tsx', 71, 25),
                                    file('api/products/search.py', 47, 0)]})
    second = item('review-127', 'SHOP-33', 'DONE', '', '', PR='#127', Ports='port 3002', _plans=[], _path='/work/review-127',
                  _review={'number': 127, 'title': 'Faster product page', 'author': 'robin', 'branch': 'robin/product-page',
                           'additions': 58, 'deletions': 142, 'head': 'b' * 40, 'guide': '', 'approved': True,
                           'files': [file('web/product/page.tsx', 41, 120), file('web/product/photos.ts', 17, 22)]})
    return project('REVIEWS', 'Reviews', [{**first, 'Phase': 'READY'}, {**second, 'Phase': 'APPROVED'}])


def releases():
    def merged(number, title, author, hours, run=None, **more):
        return {'number': number, 'title': title, 'author': author, 'merged': ago(hours=hours).isoformat(),
                'sha': sha(number), 'run': run and {'run_id': run}, 'no_run': '', **more}

    def app(key, name, prs, live, **more):
        latest = prs[0] if prs else None
        return {'repo': 'shop', 'key': key, 'name': name, 'environment': 'production', 'prs': prs, 'live': live, 'revision': '1',
                'deploying': [], 'history': [], 'latest_ships': [pr['sha'] for pr in prs],
                'latest': latest and {'run_id': latest['run']['run_id'], 'sha': latest['sha'], 'url': 'https://example.com/run'},
                **more}

    def live(number, title, hours):
        return {'sha': sha(number), 'at': ago(hours=hours).isoformat(), 'number': number, 'title': title,
                'url': 'https://example.com/run'}
    web = [merged(126, 'feat: show stock on the product card', 'robin', 2, 903),
           merged(124, 'fix: keep the cart after sign-in', 'alice', 5, 902),
           merged(121, 'feat: larger product photos', 'sam', 26, 901)]
    api = [merged(125, 'feat: store gift card balances', 'alice', 3, 911, migrations=['api/shop/migrations/0042_gift_cards.py'])]
    return [app('web', 'Web shop', web, live(119, 'feat: new order page', 49)),
            app('api', 'Shop API', api, live(118, 'perf: faster stock lookup', 52))]


def snapshot():
    boards = [checkout(),
              project('SEARCH', 'Search', [item('synonyms', 'SHOP-51', 'BUILDING', '', ''), item('typo-help', 'SHOP-52', 'DESIGN', '', '')],
                      workers=[agent('synonyms', 'build')]),
              project('MOBILE', 'Mobile app', [item('push-alerts', 'SHOP-60', 'QUEUE', '', '')]),
              project('QUICK', 'Quick tasks', [item('footer-year', 'SHOP-63', 'BUILDING', '', '')], workers=[agent('footer-year', 'build')]),
              reviews()]
    for wanted in boards[0]['items']:
        wanted['_cost'] = {'tokens': 640_000, 'minutes': 38, 'over': False}
    tracker = {'key_pattern': 'SHOP-\\d+', 'issue_url': 'https://example.com/{key}'}
    writes = dict.fromkeys(('tracker', 'push', 'label', 'merge', 'approval', 'release'), 'on')
    return {
        'projects': boards, 'dispatcher': 'term-dispatcher', 'repos': {'shop': {'github': 'acme/shop', 'tracker': tracker}},
        'areas': {'team_reviews': 'on', 'releases': 'on'}, 'writes': writes, 'dry': False, 'read_only': False,
        'services': [], 'docker': [], 'usage': {}, 'phase_table': phases.table(), 'releases': releases(), 'history': [],
        'actions': [], 'errors': {}, 'at': time.time(), 'watchdogAt': time.time(), 'version': 1,
        'review_check': {'state': 'complete', 'at': local(minutes=6)[11:], 'empty': False},
        'needs': [need('CHECKOUT', 'gift-cards', 'SIGNOFF_OWNER', 'Can one order use more than one gift card? I recommend yes, up to five.',
                       link='projects/CHECKOUT/plans/gift-cards-plan.md')],
    }


PLAN = '''# Gift cards

Customers can buy a gift card, send it by email and pay with it at checkout.

## Decision for you

Can one order use more than one gift card?

| Option | What the customer sees | Cost |
|---|---|---|
| **A. Up to five (recommended)** | Cards add up until the order is paid | One more table |
| B. Only one | A second card is refused | Simplest, but support gets the questions |

## How it works

```
Cart  ->  Enter a code  ->  Check the balance  ->  Pay the rest by card
                                   |
                                   +->  Used up: "This gift card is empty"
```

## Steps

1. Store cards and their balance. A payment and its refund are both entries, so the history stays complete.
2. Add the code field to checkout, with a clear message for a wrong, used or expired code.
3. Send the card by email after the payment is confirmed.
'''


# Drawings of the products in a 100 x 100 box.
SHIRT = 'M34 20 18 30 8 50l14 7 5-9v36h46V48l5 9 14-7-10-20-16-10q-16 14-32 0z'
MUG = 'M24 26h44v10h8q12 0 12 14t-12 14h-8v6q0 10-10 10H34q-10 0-10-10zM68 44v12h6q6 0 6-6t-6-6z'
SOCKS = 'M40 12h26v40q0 6-5 10L42 80q-8 7-16 0t-1-16l15-14z'
GOODS = [('Linen shirt', '$48', '#dbe9e0', '#4d8265', SHIRT), ('Clay mug', '$16', '#f3e0d6', '#b56a48', MUG),
         ('Wool socks', '$12', '#dfe5f3', '#5a72a8', SOCKS)]


def box(x, y, w, h, color, radius=8):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def text(x, y, value, size=18, color='#1f2937', weight=400, anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(value)}</text>'


def product(x, y, w, h, back, color, shape):
    size = min(w, h) * .8 / 100
    place = f'translate({x + w / 2 - 50 * size} {y + h / 2 - 50 * size}) scale({size})'
    return box(x, y, w, h, back, 12) + f'<path transform="{place}" d="{shape}" fill="{color}" fill-rule="evenodd"/>'


def message(title, hint, mark, color):
    return [f'<circle cx="400" cy="200" r="52" fill="{color}"/>', text(400, 218, mark, 50, '#fff', 700, 'middle'),
            text(400, 304, title, 30, weight=700, anchor='middle'), text(400, 342, hint, 20, '#6b7280', anchor='middle')]


def search_results(color, shirts):
    parts = [text(32, 108, 'Shirts', 28, weight=700)]
    for index, label in enumerate(('Size M', color, 'Under $50')):
        parts += [box(32 + index * 140, 126, 126, 38, '#dcfce7', 19), text(95 + index * 140, 151, label, 17, '#14532d', 600, 'middle')]
    for index, (label, shade) in enumerate(zip(('Linen shirt', 'Oxford shirt', 'Work shirt'), shirts, strict=True)):
        x = 32 + index * 250
        parts += [product(x, 186, 232, 210, '#eef1ee', shade, SHIRT), text(x, 428, label, 20, weight=600), text(x, 456, '$48', 18, '#6b7280')]
    return parts


def cart(heading, lines, removed=False):
    parts = [text(32, 108, 'Your cart', 28, weight=700)]
    for index, (label, price, *look) in enumerate(GOODS[:2] if removed else GOODS):
        y = 130 + index * 100
        parts += [product(32, y, 84, 84, *look), text(136, y + 38, label, 21, weight=600), text(136, y + 66, 'Qty 1', 17, '#6b7280'),
                  text(460, y + 50, price, 21, weight=600, anchor='end')]
    if removed:
        parts += [box(32, 340, 428, 60, '#1f2937', 12), text(56, 377, 'Wool socks removed', 19, '#fff'), text(436, 377, 'Undo', 19, '#86efac', 700, 'end')]
    parts += [box(500, 90, 268, 340, '#f3f4f6', 14), text(524, 132, heading, 22, weight=700)]
    parts += [text(524, 170 + index * 32, line, 19, '#4b5563') for index, line in enumerate(lines)]
    return parts + [text(524, 326, f'Total  ${74 if removed else 86}', 26, weight=700), box(524, 352, 220, 54, '#14532d', 10),
                    text(634, 386, 'Check out', 20, '#fff', 700, 'middle')]


SUMMARY = ('Summary', ['Delivery  $4', 'Tax  $6'])
# The drawings that stand in for the screenshots of an agent, by file name.
PICTURES = {
    '01-cart-preview.png': cart(*SUMMARY),
    '02-saved-address.png': cart('Deliver to', ['Alice Example', '12 Garden Lane', 'Change address']),
    '03-item-removed.png': cart(*SUMMARY, removed=True),
    '04-empty-cart.png': message('Your cart is empty', 'Add something you like.', '0', '#9ca3af'),
    '05-order-placed.png': message('Order placed', 'Thank you! We sent you an email.', '\u2713', '#15803d'),
    '01-size-and-price.png': search_results('Any color', ('#4d8265', '#5a72a8', '#b56a48')),
    '02-by-color.png': search_results('Green', ('#4d8265', '#6f9c5a', '#2f6b5e')),
    '03-no-results.png': message('No products found', 'Try fewer filters.', '?', '#9ca3af'),
}


def shop_picture(name):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" font-family="system-ui, sans-serif">'
            + box(0, 0, 800, 500, '#fff', 0) + box(0, 0, 800, 56, '#14532d', 0) + text(32, 37, 'Fern & Field', 22, '#fff', 700)
            + ''.join(PICTURES[name]) + '</svg>')


COVER = '''<!doctype html><meta charset="utf-8"><title>Cover</title><style>
* { box-sizing:border-box; margin:0 }
body { width:1600px; height:1000px; overflow:hidden; position:relative; background:#0f1830; color:#fff;
  font-family:-apple-system,system-ui,sans-serif }
header { display:flex; align-items:center; gap:32px; padding:56px 80px 0 }
header img { width:136px; height:136px }
h1 { font-size:88px; line-height:1; letter-spacing:-3px; font-weight:700 }
ul { margin-left:auto; padding:0; list-style:none; font-size:30px; line-height:1.55; font-weight:600 }
li::before { content:'\\2713'; margin-right:14px; color:#86efac }
p { padding-top:14px; font-size:36px; line-height:1.2; color:#abc1ff }
.panel { position:absolute; left:80px; top:240px; width:1440px; height:800px; border-radius:24px; overflow:hidden;
  border:2px solid #3b4a70; background:#101216 }
iframe { border:0; width:1108px; height:616px; transform:scale(1.3); transform-origin:0 0 }
</style><header><img src="/icon.png" alt=""><div><h1>Mission Control</h1>
<p>Your agents do the work. You make the decisions.</p></div>
<ul><li>Learns your repos</li><li>Adjusts to your workflow</li><li>Modular</li></ul></header>
<div class="panel"><iframe src="/"></iframe></div>
<script>
// Show the first item from its top edge, once the board is drawn.
const board = document.querySelector('iframe').contentWindow
const wait = setInterval(() => {
  const card = board.document.querySelector('#projects .box')
  if (!card) return
  clearInterval(wait)
  board.document.documentElement.style.overflow = 'hidden'
  board.scrollTo(0, card.getBoundingClientRect().top + board.scrollY - 8)
}, 100)
</script>'''


class Page(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, body, kind='text/html'):
        body = body if isinstance(body, bytes) else body.encode()
        self.send_response(200)
        self.send_header('Content-Type', kind + ('' if kind.startswith('image/png') else '; charset=utf-8'))
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def file(self, *path):
        with open(os.path.join(BIN, *path), 'rb') as f:
            self.send(f.read(), TYPES.get(os.path.splitext(path[-1])[1], 'text/html'))

    def do_GET(self):
        url = urlparse(self.path)
        name = os.path.basename(url.path)
        if url.path == '/':
            self.file('dashboard.html')
        elif url.path == '/api':
            self.send(json.dumps(snapshot()), 'application/json')
        elif url.path == '/dashboard.css':
            self.file(name)
        elif url.path in SCRIPTS:
            self.file(*url.path[1:].split('/'))
        elif url.path == '/icon.png':
            self.file('..', 'orca', 'icon.png')
        elif url.path == '/shot':
            self.send(shop_picture(os.path.basename(parse_qs(url.query)['f'][0])), 'image/svg+xml')
        elif url.path == '/plan':
            with open(os.path.join(BIN, 'plan.html'), encoding='utf-8') as f:
                page = f.read()
            agents = '<div class="agents"><a href="/agent?terminal=design">Talk to design ↗</a></div>'
            for mark, value in (('{{TITLE}}', 'CHECKOUT/plans/gift-cards-plan.md'), ('{{AGENTS}}', agents), ('{{MD}}', html.escape(PLAN))):
                page = page.replace(mark, value)
            self.send(page)
        elif url.path == '/cover':
            self.send(COVER)
        else:
            self.send_error(404)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', type=int, default=8797)
    port = parser.parse_args().port
    print(f'http://127.0.0.1:{port}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', port), Page).serve_forever()


if __name__ == '__main__':
    main()
