import hashlib
import hmac
import json

from odoo.tests import HttpCase, tagged

API = '/panda/api'


@tagged('post_install', '-at_install')
class TestPandaApi(HttpCase):

    def call(self, path, token=None, body=None, post=False):
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        data = json.dumps(body if body is not None else {}) if (post or body is not None) else None
        r = self.url_open(API + path, data=data, headers=headers)
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, {}

    def register(self, email='api@example.com', name='Api User'):
        s, j = self.call('/auth/register', body={'name': name, 'email': email, 'phone': '0800', 'password': 'secret123'})
        self.assertEqual(s, 200, j)
        return j['token']

    def test_auth_and_ownership(self):
        tok = self.register()
        s, j = self.call('/auth/register', body={'name': 'D', 'email': 'API@example.com', 'password': 'secret123'})
        self.assertEqual(s, 409)                                   # email match is case-insensitive
        self.assertEqual(self.call('/auth/login', body={'email': 'api@example.com', 'password': 'bad'})[0], 401)
        self.assertEqual(self.call('/auth/login', body={'email': 'nobody@example.com', 'password': 'x'})[0], 401)
        s, j = self.call('/auth/login', body={'email': 'api@example.com', 'password': 'secret123'})
        self.assertEqual(s, 200); self.assertTrue(j['token'])
        self.assertEqual(self.call('/orders', token='garbage')[0], 401)
        # the user created is a portal user, never an internal one
        user = self.env['res.users'].search([('login', '=', 'api@example.com')])
        self.assertTrue(user._is_portal())
        # token is stored hashed
        self.assertFalse(self.env['panda.api.token'].search([('key_hash', '=', tok)]))
        self.assertTrue(self.env['panda.api.token'].search([('key_hash', '=', hmac_sha256(tok))]))

    def test_order_lifecycle_via_api(self):
        tok = self.register()
        svc = self.env.ref('panda_laundry.svc_wash_fold')
        s, j = self.call('/orders/create', tok, {'items': [{'service_id': svc.id, 'qty': 2}], 'pickup_address': 'x',
                                                   'pickup_datetime': '2026-12-22 09:00:00'})
        self.assertEqual(s, 201, j); oid = j['order']['id']
        self.assertEqual(self.call('/orders/create', tok, {'items': [{'service_id': svc.id, 'qty': 1}], 'pickup_address': 'x',
                                                           'pickup_datetime': 'tomorrow'})[0], 400)
        self.env['panda.order'].browse(oid).action_confirm()
        s, j = self.call(f'/orders/{oid}/cancel', tok, post=True)
        self.assertEqual(s, 200)                                   # confirmed orders can still be cancelled
        self.assertEqual(self.call(f'/orders/{oid}/cancel', tok, post=True)[0], 409)   # but not twice

    def test_rider_flow_with_cash(self):
        customer_tok = self.register()
        partner = self.env['res.users'].search([('login', '=', 'api@example.com')]).partner_id
        ruser = self.env['res.users'].create({'name': 'Rider Joe', 'login': 'joe@example.com', 'password': 'riderpass1',
                                              'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        rider = self.env['panda.rider'].create({'name': 'Joe', 'phone': '0805', 'user_id': ruser.id})
        s, j = self.call('/auth/login', body={'email': 'joe@example.com', 'password': 'riderpass1'})
        rtok = j['token']; self.assertTrue(j['profile']['is_rider'])
        order = self.env['panda.order'].create({
            'partner_id': partner.id, 'pickup_address': '9 Road', 'rider_id': rider.id, 'payment_method': 'cash',
            'delivery_fee': 1500, 'line_ids': [(0, 0, {'service_id': self.env.ref('panda_laundry.svc_wash_fold').id, 'qty': 1})]})
        order.action_confirm()
        self.assertEqual(self.call('/rider/orders', customer_tok)[0], 403)               # customers can't use rider API
        s, j = self.call('/rider/orders', rtok); self.assertEqual([o['id'] for o in j['orders']], [order.id])
        self.assertEqual(j['orders'][0]['customer']['name'], partner.name)
        self.assertEqual(self.call('/rider/location', rtok, {'latitude': 95, 'longitude': 3})[0], 400)
        self.assertEqual(self.call('/rider/location', rtok, {'latitude': 'x'})[0], 400)
        self.assertEqual(self.call('/rider/location', rtok, {'latitude': 6.45, 'longitude': 3.39})[0], 200)
        # customer now sees the rider's position
        s, j = self.call(f'/orders/{order.id}', customer_tok)
        self.assertEqual((j['order']['rider']['name'], j['order']['rider']['latitude']), ('Joe', 6.45))
        s, j = self.call(f'/rider/orders/{order.id}/advance', rtok, post=True)
        self.assertEqual(j['order']['state'], 'picked_up')
        self.assertEqual(self.call(f'/rider/orders/{order.id}/advance', rtok, post=True)[0], 409)  # in the wash
        order.action_start_wash(); order.action_ready()
        s, j = self.call(f'/rider/orders/{order.id}/advance', rtok, post=True)
        self.assertEqual(j['order']['state'], 'out_for_delivery')
        s, j = self.call(f'/rider/orders/{order.id}/advance', rtok, {'cash_collected': True})
        self.assertEqual((j['order']['state'], j['order']['payment_state']), ('done', 'paid'))
        # a different rider can't touch it
        other = self.env['res.users'].create({'name': 'O', 'login': 'o@example.com', 'password': 'otherpass1',
                                              'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        self.env['panda.rider'].create({'name': 'Other', 'user_id': other.id})
        otok = self.call('/auth/login', body={'email': 'o@example.com', 'password': 'otherpass1'})[1]['token']
        self.assertEqual(self.call(f'/rider/orders/{order.id}/advance', otok, post=True)[0], 404)

    def test_cleaner_flow(self):
        partner = self.env['res.partner'].create({'name': 'Client', 'email': 'cl@example.com'})
        ruser = self.env['res.users'].create({'name': 'Cleaner', 'login': 'cleaner@example.com', 'password': 'cleanpass1',
                                              'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        cleaner = self.env['panda.rider'].create({'name': 'Amaka', 'role': 'cleaner', 'user_id': ruser.id})
        order = self.env['panda.order'].create({
            'partner_id': partner.id, 'delivery_mode': 'onsite', 'pickup_address': '3 Close', 'rider_id': cleaner.id,
            'line_ids': [(0, 0, {'service_id': self.env.ref('panda_laundry.svc_home').id, 'qty': 2})]})
        order.action_confirm()
        tok = self.call('/auth/login', body={'email': 'cleaner@example.com', 'password': 'cleanpass1'})[1]['token']
        s, j = self.call(f'/rider/orders/{order.id}/advance', tok, post=True)
        self.assertEqual((s, j['order']['state']), (200, 'in_progress'))
        self.assertEqual(j['order']['rider']['role'], 'cleaner')
        s, j = self.call(f'/rider/orders/{order.id}/advance', tok, post=True)
        self.assertEqual(j['order']['state'], 'done')

    def test_paystack_webhook(self):
        icp = self.env['ir.config_parameter'].sudo(); icp.set_str('panda_laundry.paystack_secret', 'sk_test_hook')
        partner = self.env['res.partner'].create({'name': 'Payer', 'email': 'p@example.com'})
        order = self.env['panda.order'].create({
            'partner_id': partner.id, 'pickup_address': 'x', 'delivery_fee': 0,
            'line_ids': [(0, 0, {'service_id': self.env.ref('panda_laundry.svc_wash_fold').id, 'qty': 1})]})   # 1200
        cur = order.currency_id.name

        def hook(amount, secret='sk_test_hook', event='charge.success', signed=True):
            raw = json.dumps({'event': event, 'data': {'status': 'success', 'amount': amount, 'currency': cur,
                                                       'reference': 'r1', 'metadata': {'order_id': order.id}}}).encode()
            sig = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest() if signed else ''
            return self.url_open('/panda/paystack/webhook', data=raw, headers={'x-paystack-signature': sig,
                                                                               'Content-Type': 'application/json'})
        self.assertEqual(hook(120000, signed=False).status_code, 401)
        self.assertEqual(hook(120000, secret='wrong').status_code, 401)
        self.assertEqual(order.payment_state, 'unpaid')
        self.assertEqual(hook(5).status_code, 200); self.assertEqual(order.payment_state, 'unpaid')       # wrong amount
        self.assertEqual(hook(120000, event='charge.failed').status_code, 200); self.assertEqual(order.payment_state, 'unpaid')
        self.assertEqual(hook(120000).status_code, 200); self.assertEqual(order.payment_state, 'paid')
        self.assertEqual(hook(120000).status_code, 200)                                                    # idempotent
        icp.set_str('panda_laundry.paystack_secret', '')
        self.assertEqual(hook(120000, secret='').status_code, 401)                                         # unconfigured = closed

    def test_catalogue_endpoints(self):
        s, j = self.call('/services')
        self.assertEqual(s, 200)
        self.assertEqual({x['fulfilment'] for x in j['services']}, {'facility', 'onsite'})
        self.assertEqual(self.call('/branches')[1]['branches'][0]['name'], 'Main Branch')


def hmac_sha256(value):
    return hashlib.sha256(value.encode()).hexdigest()
