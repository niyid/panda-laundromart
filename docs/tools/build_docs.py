#!/usr/bin/env python3
"""Generate docs/index.html from docs/screenshots/manifest.json.   usage: build_docs.py <docs_dir>"""
import html, json, sys
docs = sys.argv[1]
M = {e['file'].split('-')[0]: e for e in json.load(open(f'{docs}/screenshots/manifest.json'))}
esc = html.escape
GROUPS = [
    ('Getting around', 'Sign in and open the app.', ['01', '02']),
    ('Running the day', 'From a new order to a paid invoice, for both laundry and on-site cleaning.', ['03', '04', '05', '06', '07', '08', '09', '10', '11']),
    ('Setting up the shop', 'Services and prices, staff, branches and machines.', ['12', '13', '14', '15', '16', '17', '18']),
    ('Customers and integrations', 'Customer history, payment and push settings, and the API the Android app uses.', ['19', '20', '21']),
]
def fig(k):
    e = M[k]; f = f"screenshots/{e['file']}"
    return (f'<figure><a href="{f}" target="_blank" rel="noopener"><img src="{f}" alt="{esc(e["title"])}" loading="lazy" width="1920" height="1080"></a>'
            f'<figcaption><strong>{esc(e["title"])}</strong><span>{esc(e["caption"])}</span></figcaption></figure>')
gallery = ''.join(f'<h3>{esc(t)}</h3><p class="muted">{esc(d)}</p><div class="grid">{"".join(fig(k) for k in ks if k in M)}</div>' for t, d, ks in GROUPS)
FEATURES = [
    ('🧺', 'Laundry & item care', 'Wash & fold, wash & iron, dry cleaning, bedding, shoes, curtains and carpets. We collect and return, or the customer drops off.'),
    ('🏠', 'Cleaning at the customer’s place', 'Home, deep, office and sofa cleaning with an address, a visit time and a cleaner. Its own simple flow: Confirmed, In Progress, Completed.'),
    ('🛵', 'Riders, cleaners & live tracking', 'Staff sign in to the same app, see their jobs and share location. Customers see them on the map while they are on the way.'),
    ('🏬', 'Multiple branches', 'One system for every outlet: separate machines, riders and addresses. Customers choose a branch when ordering.'),
    ('💳', 'Paystack online payments', 'Pay now from the app. Paid only when Paystack confirms the exact amount and currency; signed webhook as a safety net.'),
    ('🔔', 'Push notifications', 'Firebase pushes at every status change and on payment, plus an email from the order history.'),
    ('⭐', 'Loyalty points', 'Customers earn points on completed orders and see them in the app and on their customer record.'),
    ('🧾', 'Real invoicing', 'One click creates an Odoo Accounting invoice. Works with the Nigerian chart of accounts (l10n_ng).'),
]
feat = ''.join(f'<div class="card"><div class="ico">{i}</div><h3>{esc(t)}</h3><p>{esc(d)}</p></div>' for i, t, d in FEATURES)
API = [('POST', 'auth/register · auth/login', 'Create a customer account / sign in; returns a bearer token'), ('GET', 'services · branches', 'Public catalogue (prices, units, laundry vs on-site)'),
       ('GET · POST', 'profile', 'View and update name, phone, address, push token'), ('GET', 'orders', 'The customer’s orders, with rider position when on the way'),
       ('POST', 'orders/create', 'Place a laundry or on-site cleaning order'), ('POST', 'orders/&lt;id&gt;/cancel', 'Cancel while requested or confirmed'),
       ('POST', 'orders/&lt;id&gt;/pay · pay/verify', 'Start a Paystack payment / confirm it'), ('GET', 'rider/orders', 'Jobs assigned to a rider or cleaner'),
       ('POST', 'rider/location', 'Share live position'), ('POST', 'rider/orders/&lt;id&gt;/advance', 'Start job, out for delivery, delivered (with cash collected)')]
api = ''.join(f'<tr><td><code>{m}</code></td><td><code>/panda/api/{p}</code></td><td>{d}</td></tr>' for m, p, d in API)
PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Panda Laundromart: laundry &amp; cleaning management for Odoo 20 and Android</title>
<meta name="description" content="Open-source laundry and cleaning management: an Odoo 20 module with a REST API and an Android app for customers, riders and cleaners.">
<link rel="icon" href="media/panda-logo.png">
<style>
:root{--bg:#f4f8ff;--card:#fff;--ink:#0f1f3d;--muted:#5b6b88;--blue:#0b6bde;--navy:#0b3d91;--yellow:#ffc107;--line:#dbe5f5;--code:#0f172a}
@media (prefers-color-scheme:dark){:root{--bg:#0a1427;--card:#111e38;--ink:#e6edf9;--muted:#9fb0cf;--line:#1f3157;--blue:#5aa2ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--blue)}main{max-width:1120px;margin:0 auto;padding:0 20px 64px}
header.hero{background:linear-gradient(160deg,#0b3d91,#0b6bde 60%,#2b8cff);color:#fff;padding:48px 20px 56px}
.hero-in{max-width:1120px;margin:0 auto;display:flex;gap:36px;align-items:center;flex-wrap:wrap}
.hero img{width:210px;height:210px;filter:drop-shadow(0 8px 24px rgba(0,0,0,.35))}.hero h1{margin:0;font-size:clamp(2rem,5vw,3.4rem);line-height:1.1}
.hero p{margin:.7rem 0 1.2rem;font-size:1.15rem;max-width:620px;color:#e3eeff}
.btn{display:inline-block;padding:.7rem 1.2rem;border-radius:10px;background:var(--yellow);color:#1b2438;font-weight:700;text-decoration:none;margin:0 .5rem .5rem 0}
.btn.ghost{background:transparent;color:#fff;border:2px solid rgba(255,255,255,.7)}
h2{font-size:1.8rem;margin:3rem 0 .4rem}h3{margin:2rem 0 .2rem}.muted{color:var(--muted);margin:.1rem 0 1rem}
video{width:100%;border-radius:14px;background:#000;box-shadow:0 10px 36px rgba(11,61,145,.28)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.card h3{margin:.3rem 0 .3rem;font-size:1.05rem}.card p{margin:0;color:var(--muted);font-size:.95rem}.ico{font-size:1.8rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:20px}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
figure img{display:block;width:100%;height:auto;border-bottom:1px solid var(--line)}figcaption{padding:12px 16px}figcaption strong{display:block}figcaption span{color:var(--muted);font-size:.92rem}
pre{background:var(--code);color:#e2e8f0;padding:16px 18px;border-radius:12px;overflow:auto;font-size:.9rem;line-height:1.5}code{font-family:ui-monospace,Menlo,Consolas,monospace}
p code,td code,li code{background:rgba(11,107,222,.12);padding:.1em .4em;border-radius:5px;font-size:.88em}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;font-size:.93rem}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line);vertical-align:top}th{background:rgba(11,107,222,.1)}.scroll{overflow-x:auto}
.flow{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:center;margin:1rem 0}.node{background:var(--card);border:2px solid var(--blue);border-radius:12px;padding:12px 16px;text-align:center;font-weight:600}
.node small{display:block;font-weight:400;color:var(--muted)}.arrow{color:var(--blue);font-size:1.4rem}
.note{border-left:5px solid var(--yellow);background:var(--card);padding:12px 16px;border-radius:0 10px 10px 0;margin:1rem 0}
ul.tick{padding-left:1.2rem}ul.tick li{margin:.35rem 0}footer{text-align:center;color:var(--muted);padding:28px 20px;border-top:1px solid var(--line)}
</style></head><body>
<header class="hero"><div class="hero-in"><img src="media/panda-logo.png" alt="Panda Laundromart logo">
<div><h1>Panda Laundromart</h1><p>Laundry and cleaning management on open-source Odoo 20, with an Android app for customers, riders and cleaners.</p>
<a class="btn" href="#tour">Watch the 100-second tour</a><a class="btn ghost" href="https://github.com/niyid/panda-laundromart">View on GitHub</a><a class="btn ghost" href="#quickstart">Quick start</a></div></div></header>
<main>
<h2 id="tour">Guided tour</h2><p class="muted">Every screen below, in order, in a short captioned video.</p>
<video controls preload="metadata" poster="screenshots/03-orders-kanban.png"><source src="media/panda-tour.mp4" type="video/mp4">Your browser can’t play this video. <a href="media/panda-tour.mp4">Download it</a> or browse the screenshots below.</video>

<h2>What it does</h2><div class="cards">@@FEATURES@@</div>

<h2 id="screens">Back office screenshots</h2>
<p class="muted">Real screens from Odoo 20 with demo data: 14 orders across every stage, two branches, riders and a cleaner. Click any image for full size.</p>
@@GALLERY@@

<h2>The Android app</h2>
<p>Customers install <strong>Panda</strong> from the project’s Android build (Kotlin + Jetpack Compose, with the Panda logo). It talks to the Odoo API shown above.</p>
<ul class="tick"><li><strong>Sign up / log in</strong> with email and password.</li><li><strong>Two tabs of services:</strong> “Laundry &amp; item care” and “Cleaning at your place”, with quantities and live totals.</li>
<li><strong>Checkout:</strong> pick a branch, pickup &amp; delivery or drop-off (or an address and visit time for cleaning), and cash, transfer or pay-now with Paystack.</li>
<li><strong>My Orders:</strong> live progress, rider or cleaner with call and map buttons, pay-now and cancel.</li><li><strong>My Jobs</strong> (for riders and cleaners): assigned jobs, live location sharing, start / complete / delivered.</li>
<li><strong>Push notifications</strong> on every status change, and a profile with loyalty points.</li></ul>
<div class="note"><strong>No app screenshots here yet.</strong> The Android app is built from <code>android/</code> in Android Studio, and these docs only show screens that were captured from a running system. Add device screenshots to <code>docs/screenshots/</code> once you have run it.</div>

<h2>How it fits together</h2>
<div class="flow"><div class="node">Android app<small>customers · riders · cleaners</small></div><span class="arrow">⇄</span><div class="node">REST API<small>/panda/api · bearer token</small></div><span class="arrow">⇄</span>
<div class="node">Odoo 20 module<small>panda_laundry</small></div><span class="arrow">⇄</span><div class="node">PostgreSQL</div></div>
<div class="flow"><div class="node">Paystack<small>payments + signed webhook</small></div><span class="arrow">⇄</span><div class="node">Odoo 20 module</div><span class="arrow">→</span><div class="node">Firebase<small>push notifications</small></div></div>

<h2 id="quickstart">Quick start</h2>
<pre><code>git clone https://github.com/niyid/panda-laundromart.git
# Install the module on an Odoo 20 server
./odoo-bin -d panda -i panda_laundry --addons-path=addons,/path/to/panda-laundromart/odoo --db-filter='^panda$'

# Run its 28 automated tests
./odoo-bin -d panda_test -i panda_laundry --test-tags /panda_laundry --stop-after-init --addons-path=addons,/path/to/panda-laundromart/odoo

# Android: open the android/ folder in Android Studio, sync Gradle, run (emulator reaches Odoo at 10.0.2.2:8069)</code></pre>
<h3>Before you go live</h3>
<ul class="tick"><li>Serve Odoo over <strong>HTTPS</strong> and set <code>--db-filter</code> so the API can find the database.</li>
<li>Set the company <strong>currency to NGN</strong> and load the Nigerian chart (<code>l10n_ng</code>) for invoicing; prices are in Naira.</li>
<li>Configure an <strong>outgoing mail server</strong>: every status change emails the customer.</li>
<li>Add the Paystack secret key (<code>panda_laundry.paystack_secret</code>) and point the Paystack webhook at <code>/panda/paystack/webhook</code>. Use test keys first.</li>
<li>For push, add <code>google-services.json</code> to <code>android/app/</code> and the Firebase service-account JSON to <code>panda_laundry.fcm_service_account</code>.</li>
<li>Give staff the <strong>Panda: Staff</strong> or <strong>Panda: Manager</strong> group; create riders and cleaners, and link each to a login user.</li></ul>

<h2>REST API</h2><div class="scroll"><table><thead><tr><th>Method</th><th>Path</th><th>Purpose</th></tr></thead><tbody>@@API@@</tbody></table></div>

<h2>Status</h2>
<ul class="tick"><li><strong>Backend:</strong> installs on Odoo 20.0 and passes 28 automated tests (workflows, riders and cleaners, Paystack and push with mocked HTTP, views). The same suite runs in GitHub Actions.</li>
<li><strong>Android:</strong> the code parses cleanly and every API call and JSON field matches the live server, but it has not yet been compiled with Gradle in the project’s test environment. Do a first sync and device run before release.</li></ul>
</main>
<footer>Panda Laundromart · LGPL-3 · <a href="https://github.com/niyid/panda-laundromart">github.com/niyid/panda-laundromart</a><br>
This page and its video are generated by <code>docs/tools/</code>.</footer></body></html>'''
open(f'{docs}/index.html', 'w').write(PAGE.replace('@@FEATURES@@', feat).replace('@@GALLERY@@', gallery).replace('@@API@@', api))
open(f'{docs}/.nojekyll', 'w').write('')
print('wrote', f'{docs}/index.html')
