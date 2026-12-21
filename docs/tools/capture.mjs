import chromium from '@sparticuz/chromium';
import { chromium as pw } from 'playwright-core';
import { execSync } from 'child_process';
import fs from 'fs';
const BASE = 'http://localhost:8069', OUT = '/tmp/shots';
const sql = q => execSync(`psql -h 127.0.0.1 -U odoo panda_demo -tAc "${q}"`, { env: { ...process.env, PGPASSWORD: 'odoo' } }).toString().trim();
const orderId = n => sql(`select id from panda_order where name='PND/2026/${n}'`);
const homeSvc = sql(`select id from panda_service where name->>'en_US'='Home Cleaning'`);
const amakaId = sql(`select id from panda_rider where name='Amaka Eze'`);
const adaId = sql(`select id from res_partner where name='Ada Obi'`);
const act = { service: 321, order: 322, machine: 323, branch: 324, rider: 325 };

const exe = await chromium.executablePath(); process.env.FONTCONFIG_PATH = '/etc/fonts'; process.env.FONTCONFIG_FILE = '/etc/fonts/fonts.conf';
const browser = await pw.launch({ executablePath: exe, args: [...chromium.args.filter(a => !['--single-process','--no-zygote'].includes(a)), '--disable-dev-shm-usage', '--no-sandbox'], headless: true });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5, locale: 'en-US', timezoneId: 'Africa/Lagos' });
const page = await ctx.newPage();
const [FROM, TO] = [Number(process.argv[2] || 1), Number(process.argv[3] || 999)];
const MF = `${OUT}/manifest.json`;
let manifest = fs.existsSync(MF) ? JSON.parse(fs.readFileSync(MF)) : []; let n = 0;
const DRY = !!process.env.DRY;
const skipping = () => n + 1 < FROM || n + 1 > TO;
const settle = async (ms = 900) => { await Promise.race([page.waitForLoadState('networkidle').catch(() => {}), page.waitForTimeout(4000)]); await page.waitForTimeout(ms); };
async function snap(slug, title, caption, prep) {
  if (skipping()) { n++; return; }
  if (DRY) { n++; const f = `${String(n).padStart(2, '0')}-${slug}.png`; if (fs.existsSync(`${OUT}/${f}`)) { manifest = manifest.filter(m => m.file !== f); manifest.push({ file: f, title, caption }); } return; }
  try {
    if (prep) await prep();
    await page.mouse.move(1270, 715); await page.waitForTimeout(300);
    n++; const file = `${String(n).padStart(2, '0')}-${slug}.png`;
    await page.screenshot({ path: `${OUT}/${file}` });
    manifest = manifest.filter(m => m.file !== file); manifest.push({ file, title, caption }); manifest.sort((a, b) => a.file.localeCompare(b.file)); fs.writeFileSync(MF, JSON.stringify(manifest, null, 2)); console.log('ok  ', file);
  } catch (e) { console.log('FAIL', slug, String(e).split('\n')[0]); }
}
const go = async (path, wait = '.o_view_controller') => { if (DRY || n + 1 > TO || n + 1 < FROM) return; const t0 = Date.now(); console.log('go', path); await page.goto(BASE + path, { waitUntil: 'domcontentloaded' }); await page.waitForSelector(wait, { timeout: 30000 }); await settle(); console.log('  ready in', Date.now() - t0, 'ms'); };

// 1. login
if (!DRY) await page.goto(`${BASE}/web/login?db=panda_demo`, { waitUntil: 'networkidle' });
await snap('login', 'Sign in', 'Staff sign in to Odoo with the shop’s own branding. Customers never see this: they use the Android app.');
if (!DRY) { await page.fill('input[name=login]', 'admin'); await page.fill('input[name=password]', 'admin');
await page.click('button[type=submit]'); await page.waitForSelector('.o_navbar', { timeout: 60000 }); await settle(1500); }

// 2. app menu
await snap('app-menu', 'One app for the whole shop', 'Panda Laundry appears alongside Invoicing and the other Odoo apps.', async () => {
  await go(`/odoo/action-${act.order}`, '.o_kanban_record');
  await page.click('.o_navbar_apps_menu button, .o_menu_toggle'); await page.waitForTimeout(800);
});
if (!DRY) await page.keyboard.press('Escape');

// 3. kanban
await go(`/odoo/action-${act.order}`, '.o_kanban_record');
await snap('orders-kanban', 'Orders board', 'Every order as a card, grouped by stage: Requested, Confirmed, In Progress, Picked Up, Washing, Ready, Out for Delivery. Payment status, branch and rider are visible at a glance.');
// 4. list
await snap('orders-list', 'Orders list', 'The same orders as a sortable list with totals. Filter by in progress, unpaid, or orders that came from the app.', async () => {
  await page.click('.o_switch_view.o_list'); await page.waitForSelector('.o_data_row'); await settle();
});
// 5. unpaid + group by branch
await snap('orders-unpaid-by-branch', 'Unpaid orders by branch', 'Filter and group orders to chase payments or compare branches.', async () => {
  await page.click('.o_searchview_dropdown_toggler'); await page.waitForTimeout(500);
  await page.getByText('Unpaid', { exact: true }).first().click(); await page.getByText('Branch', { exact: true }).first().click(); await settle();
  await page.keyboard.press('Escape'); await page.click('.o_cp_top_left, .o_control_panel', { position: { x: 5, y: 5 } }).catch(() => {});
});

// 6. laundry order (washing)
await go(`/odoo/action-${act.order}/${orderId('00002')}`, '.o_form_view');
await snap('order-laundry', 'A laundry order', 'Wash & Iron for Emeka Nwosu, now washing. The status bar shows the stage; the green button moves it to the next one.');
await snap('order-laundry-chatter', 'Customers are kept informed', 'Each stage change messages the customer (email, plus a push notification in the app). The full history stays on the order.', async () => {
  await page.locator('.o-mail-Chatter').scrollIntoViewIfNeeded(); await page.waitForTimeout(600);
});
// 7. delivery order (out for delivery, paid via Paystack)
await go(`/odoo/action-${act.order}/${orderId('00001')}`, '.o_form_view');
await snap('order-delivery-paystack', 'Out for delivery, paid online', 'Ada Obi paid with Paystack before pickup. A rider is assigned and the customer can follow them on the map in the app.');
// 8. on-site cleaning
await go(`/odoo/action-${act.order}/${orderId('00004')}`, '.o_form_view');
await snap('order-onsite-cleaning', 'Cleaning at the customer’s place', 'Home cleaning for 4 rooms. No pickup or washing steps: our cleaner is on site and the job is In Progress until completed.');
// 9. done + invoice
await go(`/odoo/action-${act.order}/${orderId('00007')}`, '.o_form_view');
await snap('order-completed-invoiced', 'Completed, paid and invoiced', 'Loyalty points are awarded on completion and a real accounting invoice is one click away.');
await snap('invoice', 'Real accounting invoice', 'Invoices use Odoo Accounting with the Nigerian chart of accounts, so the books stay in sync with the shop.', async () => {
  await page.getByText('INV/2026/00001').first().click(); await page.waitForSelector('.o_form_view', { timeout: 30000 }); await settle(1200);
});

// 10-11. services
await go(`/odoo/action-${act.service}`, '.o_list_view, .o_view_controller');
await snap('services', 'Services & pricing', 'Laundry, dry cleaning, shoes, carpets, curtains, plus home, deep and office cleaning. Price per kg, piece, pair, room, hour or m².');
await go(`/odoo/action-${act.service}/${homeSvc}`, '.o_form_view');
await snap('service-form', 'Edit a service', 'Choose whether it is done at your facility or at the customer’s location. The app shows exactly what you configure here.');

// 12-13. riders / cleaners
await go(`/odoo/action-${act.rider}`, '.o_list_view, .o_view_controller');
await snap('riders', 'Riders and cleaners', 'Delivery riders and on-site cleaners, by branch, with their last shared location.');
await go(`/odoo/action-${act.rider}/${amakaId}`, '.o_form_view');
await snap('rider-form', 'Cleaner profile', 'Staff link their own login so they can sign in to the Panda app, see their jobs and share live location with customers.');

// 14-16. branches + machines
await go(`/odoo/action-${act.branch}`, '.o_view_controller');
await snap('branches', 'Branches', 'Run several outlets from one system. Customers pick a branch when ordering.');
await go(`/odoo/action-${act.branch}/1`, '.o_form_view');
await snap('branch-form', 'Branch details', 'Each branch has its own address, machines and riders.', async () => {
  await page.getByText('Machines', { exact: true }).first().click().catch(() => {}); await settle(600);
});
await go(`/odoo/action-${act.machine}`, '.o_list_view, .o_view_controller');
await snap('machines', 'Washers and dryers', 'See which machines are free, busy or in maintenance, and which order is on each.');

// 17. customer
await go(`/odoo/action-base.action_partner_form/${adaId}`, '.o_form_view');
await snap('customer', 'Customer record', 'Every customer shows their laundry orders and loyalty points, so staff have the full picture on one screen.', async () => {
  await page.getByText('Panda App', { exact: true }).first().click().catch(() => {}); await settle(600);
});

// 18. settings (placeholder keys)
await go(`/odoo/action-base.ir_config_list_action?debug=1`, '.o_list_view, .o_view_controller');
await snap('settings', 'Payments and notifications setup', 'Paystack and Firebase keys, delivery and call-out fees live in standard Odoo system parameters. (Demo values shown.)', async () => {
  await page.fill('.o_searchview_input', 'panda_laundry'); await page.waitForTimeout(500);
  await page.locator('.o_searchview_autocomplete li, .o-dropdown-item', { hasText: 'Search Key for' }).first().click(); await settle(1200);
  const keys = await page.$$eval('.o_data_row', rows => rows.map(r => r.innerText));
  if (!keys.length || keys.some(k => !k.includes('panda_laundry'))) throw new Error('settings filter not applied: ' + JSON.stringify(keys).slice(0, 200));
});

// 19. API
const apiJson = DRY ? { services: [] } : await page.evaluate(async () => { const r = await fetch('/panda/api/services'); return await r.json(); });
const shown = { delivery_fee: apiJson.delivery_fee, onsite_fee: apiJson.onsite_fee, services: apiJson.services.slice(0, 1) };
const more = Math.max(apiJson.services.length - 1, 0);
await snap('api', 'REST API for the Android app', 'The app talks to Odoo through a token-secured JSON API. Real response from GET /panda/api/services (first service shown).', async () => {
  await page.setContent(`<body style="margin:0;background:#0f172a;font-family:ui-monospace,Menlo,Consolas,monospace;color:#e2e8f0;padding:48px">
   <div style="color:#38bdf8;font-size:26px;margin-bottom:20px">GET /panda/api/services &nbsp;<span style="color:#4ade80">200 OK</span></div>
   <pre style="font-size:21px;line-height:1.45;margin:0">${JSON.stringify(shown, null, 2).replace(/</g, '&lt;').replace(/\n  \]/, `,\n    // … ${more} more services\n  ]`)}</pre></body>`);
});
manifest.sort((a, b) => a.file.localeCompare(b.file)); fs.writeFileSync(MF, JSON.stringify(manifest, null, 2));
console.log('manifest entries', manifest.length);
await browser.close();
