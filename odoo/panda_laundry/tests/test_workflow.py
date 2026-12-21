import json
from unittest.mock import MagicMock, patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPandaWorkflow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Test Customer', 'email': 'cust@example.com'})
        cls.wash = cls.env.ref('panda_laundry.svc_wash_fold')     # 1200 / kg, facility
        cls.home = cls.env.ref('panda_laundry.svc_home')          # 5000 / room, onsite
        cls.rider = cls.env['panda.rider'].create({'name': 'Tunde', 'phone': '0803'})

    def _order(self, service=None, qty=2, **kw):
        service = service or self.wash
        vals = {'partner_id': self.partner.id, 'pickup_address': '1 Test St', 'delivery_fee': 1500,
                'line_ids': [(0, 0, {'service_id': service.id, 'qty': qty})]}
        vals.update(kw)
        return self.env['panda.order'].create(vals)

    # ---- basics ----
    def test_totals_sequence_branch(self):
        o = self._order()
        self.assertEqual(o.amount_items, 2400)
        self.assertEqual(o.amount_total, 3900)
        self.assertTrue(o.name.startswith('PND/'))
        self.assertEqual(o.branch_id.name, 'Main Branch')
        self.assertEqual(o.line_ids.price_unit, 1200)

    def test_validation(self):
        with self.assertRaises(ValidationError):   # pickup & delivery needs an address
            self._order(pickup_address=False)
        with self.assertRaises(ValidationError):   # on-site needs an address too
            self._order(service=self.home, delivery_mode='onsite', pickup_address=False)
        with self.assertRaises(ValidationError):
            self._order(qty=0)
        empty = self.env['panda.order'].create({'partner_id': self.partner.id, 'pickup_address': 'x'})
        with self.assertRaises(UserError):
            empty.action_confirm()

    # ---- facility flow ----
    def test_facility_flow_points_and_guards(self):
        o = self._order()
        with self.assertRaises(UserError):
            o.action_ready()                        # can't skip ahead
        o.action_confirm(); o.action_pick_up(); o.action_start_wash(); o.action_ready()
        with self.assertRaises(UserError):
            o.action_out_for_delivery()             # no rider assigned
        o.rider_id = self.rider
        o.action_out_for_delivery(); o.action_done()
        self.assertEqual(o.state, 'done')
        self.assertEqual(o.points_awarded, 39)      # 3900 // 100
        self.assertEqual(self.partner.panda_points, 39)
        with self.assertRaises(UserError):
            o.action_cancel()                       # completed orders can't be cancelled

    def test_points_awarded_once(self):
        o = self._order(delivery_mode='drop_off', delivery_fee=0)
        o.action_confirm(); o.action_pick_up(); o.action_start_wash(); o.action_ready(); o.action_done()
        self.assertEqual(self.partner.panda_points, 24)
        self.assertEqual(o.delivery_mode, 'drop_off')   # no rider needed for drop-off

    def test_customer_gets_message_each_step(self):
        o = self._order()
        before = len(o.message_ids)
        o.action_confirm()
        self.assertGreater(len(o.message_ids), before)
        self.assertIn(self.partner, o.message_ids[0].partner_ids)

    # ---- on-site cleaning flow ----
    def test_onsite_flow(self):
        o = self._order(service=self.home, qty=3, delivery_mode='onsite', delivery_fee=0)
        self.assertEqual(o.amount_total, 15000)
        o.action_confirm(); o.action_start_job()
        self.assertEqual(o.state, 'in_progress')
        o.action_done()
        self.assertEqual(o.state, 'done')
        self.assertEqual(o.points_awarded, 150)

    def test_cancel_and_reset(self):
        o = self._order(); o.action_confirm(); o.action_cancel()
        self.assertEqual(o.state, 'cancelled')
        o.action_reset_draft(); self.assertEqual(o.state, 'draft')

    # ---- rider visibility ----
    def test_rider_location_privacy(self):
        self.rider.write({'latitude': 6.5, 'longitude': 3.3})
        o = self._order(rider_id=self.rider.id)
        o.action_confirm()
        self.assertEqual(o.to_api()['rider']['latitude'], 6.5)        # en route to pickup
        o.action_pick_up(); o.action_start_wash()
        self.assertIsNone(o.to_api()['rider']['latitude'])            # hidden while in the wash
        o.action_ready(); o.action_out_for_delivery()
        self.assertEqual(o.to_api()['rider']['longitude'], 3.3)       # en route to customer
        o.action_done()
        self.assertIsNone(o.to_api()['rider']['latitude'])
        drop = self._order(delivery_mode='drop_off', rider_id=self.rider.id); drop.action_confirm()
        self.assertIsNone(drop.to_api()['rider']['latitude'])
        onsite = self._order(service=self.home, delivery_mode='onsite', rider_id=self.rider.id); onsite.action_confirm()
        self.assertEqual(onsite.to_api()['rider']['latitude'], 6.5)   # cleaner en route

    def test_rider_user_unique(self):
        user = self.env['res.users'].create({'name': 'R', 'login': 'r@example.com'})
        self.rider.user_id = user
        with self.assertRaises(ValidationError):
            self.env['panda.rider'].create({'name': 'Dup', 'user_id': user.id})

    # ---- invoicing ----
    def test_invoice(self):
        if not self.env['account.journal'].search([('type', '=', 'sale'), ('company_id', '=', self.env.company.id)], limit=1):
            self.skipTest('No sales journal: install an accounting chart (e.g. l10n_ng) to test invoicing')
        o = self._order(); o.action_confirm()
        o.action_create_invoice()
        self.assertEqual(len(o.invoice_id.invoice_line_ids), 2)      # service + delivery fee
        self.assertEqual(o.invoice_id.partner_id, self.partner)
        with self.assertRaises(UserError):
            o.action_create_invoice()                                # only once

    # ---- Paystack (HTTP mocked) ----
    def _paystack_order(self):
        self.env['ir.config_parameter'].sudo().set_str('panda_laundry.paystack_secret', 'sk_test_x')
        return self._order()

    def test_paystack_initialize(self):
        o = self._paystack_order()
        resp = MagicMock(ok=True); resp.json.return_value = {'status': True, 'data': {'authorization_url': 'https://pay.example/x'}}
        with patch('odoo.addons.panda_laundry.models.order.requests.post', return_value=resp) as post:
            url, ref = o.paystack_initialize()
        payload = post.call_args.kwargs['json']
        self.assertEqual(url, 'https://pay.example/x')
        self.assertEqual(payload['amount'], 390000)                   # kobo
        self.assertEqual(payload['metadata']['order_id'], o.id)
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer sk_test_x')
        self.assertEqual((o.paystack_reference, o.payment_method), (ref, 'card'))

    def test_paystack_initialize_errors(self):
        o = self._paystack_order()
        resp = MagicMock(ok=False, text='nope'); resp.json.return_value = {'status': False}
        with patch('odoo.addons.panda_laundry.models.order.requests.post', return_value=resp):
            with self.assertRaises(UserError):
                o.paystack_initialize()
        no_email = self.env['res.partner'].create({'name': 'No Email'})
        with self.assertRaises(UserError):
            self._order(partner_id=no_email.id).paystack_initialize()
        o.payment_state = 'paid'
        with self.assertRaises(UserError):
            o.paystack_initialize()

    def test_paystack_confirm_checks_amount_and_currency(self):
        o = self._paystack_order(); cur = o.currency_id.name
        self.assertFalse(o._paystack_confirm({'status': 'failed', 'amount': 390000, 'currency': cur}))
        self.assertFalse(o._paystack_confirm({'status': 'success', 'amount': 100, 'currency': cur}))        # underpaid
        self.assertFalse(o._paystack_confirm({'status': 'success', 'amount': 390000, 'currency': 'XXX'}))   # wrong currency
        self.assertEqual(o.payment_state, 'unpaid')
        self.assertTrue(o._paystack_confirm({'status': 'success', 'amount': 390000, 'currency': cur, 'reference': 'r1'}))
        self.assertEqual(o.payment_state, 'paid')

    def test_paystack_verify(self):
        o = self._paystack_order(); o.paystack_reference = 'ref-1'
        resp = MagicMock(ok=True)
        resp.json.return_value = {'status': True, 'data': {'status': 'success', 'amount': 390000, 'currency': o.currency_id.name, 'reference': 'ref-1'}}
        with patch('odoo.addons.panda_laundry.models.order.requests.get', return_value=resp) as get:
            self.assertTrue(o.paystack_verify())
        self.assertIn('/transaction/verify/ref-1', get.call_args.args[0])
        self.assertEqual(o.payment_state, 'paid')

    # ---- Firebase push (HTTP mocked) ----
    def test_push_noop_without_config_or_token(self):
        Push = self.env['panda.push']
        with patch.object(type(self.env.cr.postcommit), 'add') as add:
            Push.notify_partner(self.partner, 't', 'b')                    # no token, no config
            self.partner.panda_fcm_token = 'dev1'
            Push.notify_partner(self.partner, 't', 'b')                    # token but no config
            self.env['ir.config_parameter'].sudo().set_str('panda_laundry.fcm_service_account', 'not json')
            Push.notify_partner(self.partner, 't', 'b')                    # invalid config
        panda_cbs = [c for c in add.call_args_list if getattr(c.args[0], '__name__', '') == '_send']
        self.assertEqual(panda_cbs, [])   # (Odoo's own mail tracking also uses postcommit)

    def test_push_sends_fcm_v1_message(self):
        self.partner.panda_fcm_token = 'dev1'
        sa = {'project_id': 'panda-proj', 'client_email': 'x@y.iam', 'private_key': 'k'}
        self.env['ir.config_parameter'].sudo().set_str('panda_laundry.fcm_service_account', json.dumps(sa))
        with patch.object(type(self.env.cr.postcommit), 'add') as add:
            self.env['panda.push'].notify_partner(self.partner, 'Order PND/1', 'Ready!', {'order_id': 7})
        send = add.call_args.args[0]
        with patch('odoo.addons.panda_laundry.models.push._access_token', return_value='tok'), \
             patch('odoo.addons.panda_laundry.models.push.requests.post', return_value=MagicMock(ok=True)) as post:
            send()
        self.assertEqual(post.call_args.args[0], 'https://fcm.googleapis.com/v1/projects/panda-proj/messages:send')
        msg = post.call_args.kwargs['json']['message']
        self.assertEqual((msg['token'], msg['notification']['body'], msg['data']['order_id']), ('dev1', 'Ready!', '7'))
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer tok')

    def test_push_failure_never_raises(self):
        self.partner.panda_fcm_token = 'dev1'
        sa = {'project_id': 'p', 'client_email': 'x@y.iam', 'private_key': 'k'}
        self.env['ir.config_parameter'].sudo().set_str('panda_laundry.fcm_service_account', json.dumps(sa))
        with patch.object(type(self.env.cr.postcommit), 'add') as add:
            self.env['panda.push'].notify_partner(self.partner, 't', 'b')
        with patch('odoo.addons.panda_laundry.models.push._access_token', side_effect=RuntimeError('boom')):
            add.call_args.args[0]()    # must swallow the error
