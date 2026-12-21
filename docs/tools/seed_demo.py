import base64
from datetime import datetime, timedelta
admin = env.ref('base.user_admin')
env = env(user=admin)
now = datetime.utcnow().replace(second=0, microsecond=0)

co = env.company
co.write({'name': 'Panda Laundromart', 'country_id': env.ref('base.ng').id, 'street': '12 Allen Avenue', 'city': 'Ikeja',
          'phone': '+234 800 000 0000', 'email': 'hello@pandalaundromart.example',
          'logo': base64.b64encode(open('/tmp/panda_logo.png', 'rb').read()).decode()})
ngn = env['res.currency'].with_context(active_test=False).search([('name', '=', 'NGN')]); ngn.sudo().active = True
co.sudo().write({'currency_id': ngn.id})
print('chart before:', co.chart_template)
if co.chart_template != 'ng':
    env['account.chart.template'].sudo().try_loading('ng', co, install_demo=False)
print('company:', co.name, co.currency_id.name, 'chart', co.chart_template)
admin.sudo().write({'name': 'Panda Admin', 'email': 'admin@pandalaundromart.example', 'tour_enabled': False})

# ---- branches, riders, machines ----
Branch, Rider, Machine, Order = env['panda.branch'], env['panda.rider'], env['panda.machine'], env['panda.order']
ikeja = env.ref('panda_laundry.branch_main'); ikeja.write({'name': 'Panda Ikeja (Main)', 'code': 'IKJ', 'phone': '+234 800 000 0101', 'address': '12 Allen Avenue, Ikeja, Lagos'})
lekki = Branch.create({'name': 'Panda Lekki', 'code': 'LEK', 'phone': '+234 800 000 0202', 'address': '5 Admiralty Way, Lekki Phase 1, Lagos'})
now_s = lambda: now
tunde = Rider.create({'name': 'Tunde Bakare', 'phone': '+234 800 000 1001', 'branch_id': ikeja.id, 'state': 'busy', 'latitude': 6.6018, 'longitude': 3.3515, 'location_at': now})
chidi = Rider.create({'name': 'Chidi Okeke', 'phone': '+234 800 000 1002', 'branch_id': lekki.id, 'state': 'busy', 'latitude': 6.4281, 'longitude': 3.4219, 'location_at': now})
amaka = Rider.create({'name': 'Amaka Eze', 'role': 'cleaner', 'phone': '+234 800 000 1003', 'branch_id': lekki.id, 'state': 'busy', 'latitude': 6.4474, 'longitude': 3.4723, 'location_at': now})
Rider.create({'name': 'Segun Adeleke', 'phone': '+234 800 000 1004', 'branch_id': ikeja.id, 'state': 'available'})
w = {n: Machine.create({'name': n, 'machine_type': 'washer', 'capacity_kg': c, 'branch_id': ikeja.id}) for n, c in [('Washer 1', 10), ('Washer 2', 15), ('Washer 3', 20)]}
Machine.create({'name': 'Dryer 1', 'machine_type': 'dryer', 'capacity_kg': 15, 'branch_id': ikeja.id})
Machine.create({'name': 'Dryer 2', 'machine_type': 'dryer', 'capacity_kg': 20, 'branch_id': ikeja.id, 'state': 'maintenance', 'note': 'Belt replacement booked'})
lw = Machine.create({'name': 'Lekki Washer 1', 'machine_type': 'washer', 'capacity_kg': 12, 'branch_id': lekki.id})
Machine.create({'name': 'Lekki Dryer 1', 'machine_type': 'dryer', 'capacity_kg': 12, 'branch_id': lekki.id})

# ---- customers ----
def cust(name, email, phone, street):
    return env['res.partner'].create({'name': name, 'email': email, 'phone': phone, 'street': street, 'city': 'Lagos', 'country_id': env.ref('base.ng').id})
ada = cust('Ada Obi', 'ada.obi@example.com', '+234 800 000 2001', '12 Allen Avenue, Ikeja')
emeka = cust('Emeka Nwosu', 'emeka.nwosu@example.com', '+234 800 000 2002', '22 Opebi Road, Ikeja')
ngozi = cust('Ngozi Eze', 'ngozi.eze@example.com', '+234 800 000 2003', '7 Bode Thomas Street, Surulere')
funke = cust('Funke Adeyemi', 'funke.adeyemi@example.com', '+234 800 000 2004', '5 Admiralty Way, Lekki Phase 1')
ibrahim = cust('Ibrahim Musa', 'ibrahim.musa@example.com', '+234 800 000 2005', '14 Adeola Odeku Street, Victoria Island')
zainab = cust('Zainab Bello', 'zainab.bello@example.com', '+234 800 000 2006', '3 Ozumba Mbadiwe Avenue, Victoria Island')
tosin = cust('Tosin Alabi', 'tosin.alabi@example.com', '+234 800 000 2007', '18 Toyin Street, Ikeja')
chiamaka = cust('Chiamaka Okafor', 'chiamaka.okafor@example.com', '+234 800 000 2008', 'Block C, Lekki Business Park')
S = lambda x: env.ref('panda_laundry.' + x)

def mk(c, lines, mode='pickup_delivery', hours=3, pay='cash', rider=None, branch=None, steps=(), paid=False, ref=None, notes=None):
    o = Order.create({'partner_id': c.id, 'delivery_mode': mode, 'branch_id': (branch or ikeja).id,
        'pickup_address': None if mode == 'drop_off' else c.street, 'pickup_datetime': now + timedelta(hours=hours),
        'payment_method': pay, 'rider_id': rider.id if rider else False, 'source': 'app', 'notes': notes,
        'delivery_fee': 1500 if mode == 'pickup_delivery' else 0,
        'line_ids': [(0, 0, {'service_id': S(s).id, 'qty': q}) for s, q in lines]})
    for step in steps:
        getattr(o, step)()
    if ref: o.paystack_reference = ref
    if paid: o.action_mark_paid()
    return o

C, P, W, R, O, D = 'action_confirm', 'action_pick_up', 'action_start_wash', 'action_ready', 'action_out_for_delivery', 'action_done'
o1 = mk(ada, [('svc_wash_fold', 4), ('svc_dry_clean', 2)], hours=-20, pay='card', rider=tunde, steps=[C, P, W, R, O], paid=True, ref='PND-00001-9f3a1c7e', notes='Please handle the suit jacket with care.')
o2 = mk(emeka, [('svc_wash_iron', 6)], hours=-30, steps=[C, P, W]); w['Washer 2'].write({'state': 'busy', 'order_id': o2.id})
o3 = mk(ngozi, [('svc_duvet', 1), ('svc_wash_fold', 3)], hours=-50, pay='transfer', steps=[C, P, W, R])
o4 = mk(funke, [('svc_home', 4)], mode='onsite', hours=-2, pay='transfer', rider=amaka, branch=lekki, steps=[C, 'action_start_job'])
o5 = mk(ibrahim, [('svc_deep', 5)], mode='onsite', hours=20, pay='card', rider=amaka, branch=lekki, steps=[C])
o6 = mk(zainab, [('svc_shoes', 3), ('svc_curtains', 4)], hours=-6, rider=chidi, branch=lekki, steps=[C, P])
o7 = mk(tosin, [('svc_wash_fold', 8)], hours=-90, rider=tunde, steps=[C, P, W, R, O, D], paid=True)
o8 = mk(chiamaka, [('svc_office', 120)], mode='onsite', hours=-72, pay='transfer', rider=amaka, branch=lekki, steps=[C, 'action_start_job', D], paid=True)
o9 = mk(ada, [('svc_iron', 10)], mode='drop_off', hours=-120, pay='card', steps=[C, P, W, R, D], paid=True, ref='PND-00009-51de02b8')
o10 = mk(emeka, [('svc_carpet', 12)], hours=26, steps=[C])
o11 = mk(ngozi, [('svc_wash_fold', 2)], mode='drop_off', hours=5)
o12 = mk(tosin, [('svc_sofa', 2)], mode='onsite', hours=30, branch=lekki)
o13 = mk(funke, [('svc_wash_fold', 5)], mode='drop_off', hours=-26, branch=lekki, steps=[C, P, W]); lw.write({'state': 'busy', 'order_id': o13.id})
o14 = mk(ibrahim, [('svc_wash_iron', 3)], hours=-40, steps=[C, 'action_cancel'])
for o in (o2, o3):
    o.write({'rider_id': False})
w['Washer 1'].write({'state': 'busy', 'order_id': o3.id})

# ---- invoices ----
for o in (o7, o8):
    try:
        o.action_create_invoice(); inv = o.invoice_id; inv.action_post()
        env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create({}).action_create_payments()
    except Exception as e:
        print('INVOICE/PAYMENT NOTE', o.name, type(e).__name__, str(e)[:120])

# ---- loyalty points came from completed orders; demo config values (placeholders only) ----
icp = env['ir.config_parameter'].sudo()
icp.set_str('panda_laundry.paystack_secret', 'sk_test_REPLACE_WITH_YOUR_KEY')
icp.set_str('panda_laundry.onsite_fee', '1000')
admin.sudo().write({'password': 'admin'})
env.cr.commit()
print('SEEDED', Order.search_count([]), 'orders;', {s: Order.search_count([('state', '=', s)]) for s in ['draft','confirmed','in_progress','picked_up','washing','ready','out_for_delivery','done','cancelled']})
print('points:', {p.name: p.panda_points for p in env['res.partner'].search([('panda_points', '>', 0)])})
print('invoices:', [(o.name, o.invoice_id.name, o.invoice_id.state, o.invoice_id.payment_state) for o in (o7, o8)])
