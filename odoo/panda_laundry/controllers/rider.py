from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from .api import BASE, _auth, _body, _error, _json

ADVANCE = {'confirmed': 'action_pick_up', 'in_progress': 'action_done',
           'ready': 'action_out_for_delivery', 'out_for_delivery': 'action_done'}
ACTIVE = ('confirmed', 'in_progress', 'picked_up', 'washing', 'ready', 'out_for_delivery')


def _rider(partner):
    return request.env['panda.rider'].sudo().search([('user_id.partner_id', '=', partner.id)], limit=1)


def _rider_order(order):
    data = order.to_api()
    data['customer'] = {'name': order.partner_id.name, 'phone': order.partner_id.phone or ''}
    return data


class PandaRiderApi(http.Controller):

    @http.route(f'{BASE}/rider/orders', type='http', auth='public', methods=['GET'], csrf=False)
    @_auth
    def orders(self, partner):
        rider = _rider(partner)
        if not rider:
            return _error('Not a rider account', 403)
        orders = request.env['panda.order'].sudo().search(
            [('rider_id', '=', rider.id), ('state', 'in', ACTIVE), ('delivery_mode', 'in', ('pickup_delivery', 'onsite'))])
        return _json({'orders': [_rider_order(o) for o in orders]})

    @http.route(f'{BASE}/rider/location', type='http', auth='public', methods=['POST'], csrf=False)
    @_auth
    def location(self, partner):
        rider = _rider(partner)
        if not rider:
            return _error('Not a rider account', 403)
        data = _body()
        try:
            lat, lng = float(data['latitude']), float(data['longitude'])
        except (KeyError, TypeError, ValueError):
            return _error('latitude and longitude are required')
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return _error('Coordinates out of range')
        rider.write({'latitude': lat, 'longitude': lng, 'location_at': fields.Datetime.now()})
        return _json({'ok': True})

    @http.route(f'{BASE}/rider/orders/<int:order_id>/advance', type='http', auth='public', methods=['POST'], csrf=False)
    @_auth
    def advance(self, partner, order_id):
        rider = _rider(partner)
        if not rider:
            return _error('Not a rider account', 403)
        order = request.env['panda.order'].sudo().search([('id', '=', order_id), ('rider_id', '=', rider.id)], limit=1)
        if not order:
            return _error('Order not found', 404)
        method = ADVANCE.get(order.state)
        if order.state == 'confirmed' and order.delivery_mode == 'onsite':
            method = 'action_start_job'
        if not method:
            return _error('Nothing to do for this order right now', 409)
        try:
            if order.state in ('out_for_delivery', 'in_progress') and _body().get('cash_collected') and order.payment_method == 'cash':
                order.action_mark_paid()
            getattr(order, method)()
        except UserError as e:
            return _error(e.args[0] if e.args else 'Cannot update order', 409)
        return _json({'order': _rider_order(order)})
