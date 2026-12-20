import hashlib
import hmac
import json

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from .api import BASE, _auth, _error, _json


def _my_order(partner, order_id):
    return request.env['panda.order'].sudo().search([('id', '=', order_id), ('partner_id', '=', partner.id)], limit=1)


class PandaPayments(http.Controller):

    @http.route(f'{BASE}/orders/<int:order_id>/pay', type='http', auth='public', methods=['POST'], csrf=False)
    @_auth
    def pay(self, partner, order_id):
        order = _my_order(partner, order_id)
        if not order:
            return _error('Order not found', 404)
        try:
            url, ref = order.paystack_initialize()
        except UserError as e:
            return _error(e.args[0] if e.args else 'Payment error')
        return _json({'authorization_url': url, 'reference': ref})

    @http.route(f'{BASE}/orders/<int:order_id>/pay/verify', type='http', auth='public', methods=['POST'], csrf=False)
    @_auth
    def verify(self, partner, order_id):
        order = _my_order(partner, order_id)
        if not order:
            return _error('Order not found', 404)
        try:
            order.paystack_verify()
        except UserError as e:
            return _error(e.args[0] if e.args else 'Payment error')
        return _json({'order': order.to_api()})

    @http.route('/panda/paystack/webhook', type='http', auth='public', methods=['POST'], csrf=False)
    def webhook(self):
        secret = request.env['ir.config_parameter'].sudo().get_param('panda_laundry.paystack_secret') or ''
        raw = request.httprequest.get_data()
        expected = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
        given = request.httprequest.headers.get('x-paystack-signature', '')
        if not secret or not hmac.compare_digest(expected, given):
            return request.make_response('invalid signature', status=401)
        try:
            event = json.loads(raw)
        except ValueError:
            return request.make_response('bad request', status=400)
        if event.get('event') == 'charge.success':
            data = event.get('data') or {}
            order_id = (data.get('metadata') or {}).get('order_id')
            order = request.env['panda.order'].sudo().browse(int(order_id)).exists() if order_id else None
            if order:
                order._paystack_confirm(data)
        return request.make_response('ok', status=200)

    @http.route('/panda/pay/return', type='http', auth='public', methods=['GET'], csrf=False)
    def pay_return(self, **kw):
        html = ('<html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
                '<body style="font-family:sans-serif;text-align:center;padding:48px">'
                '<h2>Thanks!</h2><p>Return to the Panda app to see your order status.</p></body></html>')
        return request.make_response(html, headers=[('Content-Type', 'text/html')])
