"""REST API used by the Panda Android app. Base path: /panda/api

Auth: POST /auth/login or /auth/register returns a bearer token; send it as
`Authorization: Bearer <token>` on every other call. Tokens are stored hashed.
"""
import functools
import json
import logging
from datetime import datetime

from odoo import http
from odoo.exceptions import AccessDenied
from odoo.http import request

_logger = logging.getLogger(__name__)
BASE = '/panda/api'


def _json(payload, status=200):
    return request.make_response(
        json.dumps(payload, default=str), status=status,
        headers=[('Content-Type', 'application/json')])


def _error(message, status=400):
    return _json({'error': message}, status)


def _body():
    try:
        return json.loads(request.httprequest.get_data(as_text=True) or '{}')
    except ValueError:
        return {}


def _auth(func):
    """Resolve bearer token -> user and pass the partner to the handler."""
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        header = request.httprequest.headers.get('Authorization', '')
        token = header[7:] if header.startswith('Bearer ') else ''
        rec = request.env['panda.api.token']._resolve(token)
        if not rec:
            return _error('Invalid or expired token', 401)
        partner = rec.user_id.partner_id
        return func(self, partner, *args, **kwargs)
    return wrapper


def _profile(partner):
    return {'id': partner.id, 'name': partner.name, 'email': partner.email or '',
            'phone': partner.phone or '', 'points': partner.panda_points,
            'address': partner.street or '',
            'is_rider': bool(request.env['panda.rider'].sudo().search_count(
                [('user_id.partner_id', '=', partner.id)]))}


class PandaApi(http.Controller):

    # ---------------- auth ----------------
    @http.route(f'{BASE}/auth/register', type='http', auth='public', methods=['POST'], csrf=False)
    def register(self):
        data = _body()
        name, email = (data.get('name') or '').strip(), (data.get('email') or '').strip().lower()
        password, phone = data.get('password') or '', (data.get('phone') or '').strip()
        if not name or not email or len(password) < 6:
            return _error('Name, email and a password of at least 6 characters are required')
        Users = request.env['res.users'].sudo()
        if Users.with_context(active_test=False).search_count([('login', '=', email)]):
            return _error('An account with this email already exists', 409)
        portal = request.env.ref('base.group_portal')
        group_field = 'group_ids' if 'group_ids' in Users._fields else 'groups_id'  # renamed in Odoo 19
        user = Users.with_context(no_reset_password=True).create({
            'name': name, 'login': email, 'email': email, 'password': password,
            'phone': phone, group_field: [(6, 0, portal.ids)],
        })
        request.env.cr.commit()  # session.authenticate uses its own cursor
        return self._issue(user, email, password, data.get('device'))

    @http.route(f'{BASE}/auth/login', type='http', auth='public', methods=['POST'], csrf=False)
    def login(self):
        data = _body()
        email, password = (data.get('email') or '').strip().lower(), data.get('password') or ''
        user = request.env['res.users'].sudo().search([('login', '=', email)], limit=1)
        if not user:
            return _error('Invalid email or password', 401)
        return self._issue(user, email, password, data.get('device'))

    def _issue(self, user, email, password, device):
        try:
            request.session.authenticate(request.db, {'login': email, 'password': password, 'type': 'password'})
        except AccessDenied:
            return _error('Invalid email or password', 401)
        finally:
            request.session.logout(keep_db=True)  # API is stateless; we use bearer tokens
        token = request.env['panda.api.token']._issue(user, device)
        return _json({'token': token, 'profile': _profile(user.partner_id)})

    # ---------------- catalogue ----------------
    @http.route(f'{BASE}/services', type='http', auth='public', methods=['GET'], csrf=False)
    def services(self):
        services = request.env['panda.service'].sudo().search([])
        fee = float(request.env['ir.config_parameter'].sudo().get_param('panda_laundry.delivery_fee', '0'))
        onsite_fee = float(request.env['ir.config_parameter'].sudo().get_param('panda_laundry.onsite_fee', '0'))
        return _json({'delivery_fee': fee, 'onsite_fee': onsite_fee, 'services': [{
            'id': s.id, 'name': s.name, 'category': s.category, 'fulfilment': s.fulfilment, 'unit': s.unit, 'price': s.price,
            'description': s.description or '', 'turnaround_hours': s.turnaround_hours,
        } for s in services]})

    @http.route(f'{BASE}/branches', type='http', auth='public', methods=['GET'], csrf=False)
    def branches(self):
        return _json({'branches': [{'id': b.id, 'name': b.name, 'address': b.address or '', 'phone': b.phone or ''}
                                   for b in request.env['panda.branch'].sudo().search([])]})

    # ---------------- profile ----------------
    @http.route(f'{BASE}/profile', type='http', auth='public', methods=['GET', 'POST'], csrf=False)
    @_auth
    def profile(self, partner):
        if request.httprequest.method == 'POST':
            data, vals = _body(), {}
            for key, field in (('name', 'name'), ('phone', 'phone'), ('address', 'street'),
                               ('fcm_token', 'panda_fcm_token')):
                if data.get(key) is not None:
                    vals[field] = data[key]
            partner.sudo().write(vals)
        return _json({'profile': _profile(partner)})

    # ---------------- orders ----------------
    @http.route(f'{BASE}/orders', type='http', auth='public', methods=['GET'], csrf=False)
    @_auth
    def orders(self, partner):
        recs = request.env['panda.order'].sudo().search([('partner_id', '=', partner.id)], limit=100)
        return _json({'orders': [o.to_api() for o in recs]})

    @http.route(f'{BASE}/orders/create', type='http', auth='public', methods=['POST'], csrf=False)
    @_auth
    def create_order(self, partner):
        data = _body()
        items = data.get('items') or []
        if not items:
            return _error('Select at least one service')
        Service = request.env['panda.service'].sudo()
        lines, fulfilments = [], set()
        for item in items:
            service = Service.browse(int(item.get('service_id', 0))).exists()
            try:
                qty = float(item.get('qty', 0))
            except (TypeError, ValueError):
                qty = 0
            if not service or qty <= 0:
                return _error('Invalid service or quantity')
            fulfilments.add(service.fulfilment)
            lines.append((0, 0, {'service_id': service.id, 'qty': qty, 'price_unit': service.price}))
        if len(fulfilments) > 1:
            return _error('Laundry and on-site cleaning must be booked as separate orders')
        icp = request.env['ir.config_parameter'].sudo()
        mode = 'onsite' if fulfilments == {'onsite'} else data.get('delivery_mode', 'pickup_delivery')
        if mode not in ('pickup_delivery', 'drop_off', 'onsite'):
            return _error('Invalid delivery mode')
        if mode == 'onsite' and fulfilments != {'onsite'}:
            return _error('On-site mode only applies to on-site cleaning services')
        address = (data.get('pickup_address') or '').strip()
        if mode in ('pickup_delivery', 'onsite') and not address:
            return _error('Address is required')
        fee = 0.0
        if mode == 'pickup_delivery':
            fee = float(icp.get_param('panda_laundry.delivery_fee', '0'))
        elif mode == 'onsite':
            fee = float(icp.get_param('panda_laundry.onsite_fee', '0'))
        pickup = None
        if data.get('pickup_datetime'):
            try:
                pickup = datetime.strptime(data['pickup_datetime'], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                return _error('pickup_datetime must be "YYYY-MM-DD HH:MM:SS" (UTC)')
        method = data.get('payment_method', 'cash')
        if method not in ('cash', 'transfer', 'card'):
            return _error('Invalid payment method')
        Branch = request.env['panda.branch'].sudo()
        try:
            branch = Branch.browse(int(data.get('branch_id') or 0)).exists()
        except (TypeError, ValueError):
            branch = Branch
        branch = branch or Branch.search([], limit=1)
        order = request.env['panda.order'].sudo().create({
            'branch_id': branch.id, 'partner_id': partner.id, 'line_ids': lines, 'delivery_mode': mode,
            'pickup_address': address, 'pickup_datetime': pickup, 'notes': data.get('notes'),
            'delivery_fee': fee, 'payment_method': method, 'source': 'app',
        })
        return _json({'order': order.to_api()}, 201)

    @http.route(f'{BASE}/orders/<int:order_id>', type='http', auth='public', methods=['GET'], csrf=False)
    @_auth
    def order_detail(self, partner, order_id):
        order = request.env['panda.order'].sudo().search(
            [('id', '=', order_id), ('partner_id', '=', partner.id)], limit=1)
        return _json({'order': order.to_api()}) if order else _error('Order not found', 404)

    @http.route(f'{BASE}/orders/<int:order_id>/cancel', type='http', auth='public', methods=['POST'], csrf=False)
    @_auth
    def order_cancel(self, partner, order_id):
        order = request.env['panda.order'].sudo().search(
            [('id', '=', order_id), ('partner_id', '=', partner.id)], limit=1)
        if not order:
            return _error('Order not found', 404)
        if order.state not in ('draft', 'confirmed'):
            return _error('This order can no longer be cancelled', 409)
        order.action_cancel()
        return _json({'order': order.to_api()})
