import logging
import secrets

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

STATES = [
    ('draft', 'Requested'),
    ('confirmed', 'Confirmed'),
    ('in_progress', 'In Progress'),
    ('picked_up', 'Picked Up'),
    ('washing', 'Washing'),
    ('ready', 'Ready'),
    ('out_for_delivery', 'Out for Delivery'),
    ('done', 'Completed'),
    ('cancelled', 'Cancelled'),
]
CUSTOMER_MESSAGES = {
    'confirmed': 'Your order has been confirmed.',
    'in_progress': 'Our team has started on your job.',
    'picked_up': 'We have picked up your laundry.',
    'washing': 'Your laundry is being washed.',
    'ready': 'Your laundry is clean and ready!',
    'out_for_delivery': 'Your laundry is on its way back to you.',
    'done': 'Order completed. Thank you for choosing Panda!',
    'cancelled': 'Your order has been cancelled.',
}


class PandaOrder(models.Model):
    _name = 'panda.order'
    _description = 'Panda Laundry Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(default='New', copy=False, readonly=True)
    partner_id = fields.Many2one('res.partner', string='Customer', required=True, tracking=True, index=True)
    state = fields.Selection(STATES, default='draft', tracking=True, required=True, index=True)
    line_ids = fields.One2many('panda.order.line', 'order_id', string='Items', copy=True)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    delivery_mode = fields.Selection([
        ('pickup_delivery', 'Pickup & Delivery'),
        ('drop_off', 'Customer drops off / collects'),
        ('onsite', 'On-site service (we come to you)'),
    ], default='pickup_delivery', required=True)
    pickup_address = fields.Text()
    pickup_datetime = fields.Datetime(string='Pickup Time')
    notes = fields.Text(string='Customer Notes')
    delivery_fee = fields.Monetary(currency_field='currency_id')
    amount_items = fields.Monetary(compute='_compute_amounts', store=True, currency_field='currency_id')
    amount_total = fields.Monetary(compute='_compute_amounts', store=True, currency_field='currency_id')
    payment_method = fields.Selection([
        ('cash', 'Cash on delivery'), ('transfer', 'Bank transfer'), ('card', 'Card'),
    ], default='cash')
    payment_state = fields.Selection([('unpaid', 'Unpaid'), ('paid', 'Paid')], default='unpaid', tracking=True)
    invoice_id = fields.Many2one('account.move', readonly=True, copy=False)
    points_awarded = fields.Integer(readonly=True, copy=False)
    machine_ids = fields.One2many('panda.machine', 'order_id', string='Machines')
    source = fields.Selection([('app', 'Android App'), ('backoffice', 'Back Office')], default='backoffice')
    branch_id = fields.Many2one('panda.branch', string='Branch', tracking=True, index=True,
                                default=lambda s: s.env['panda.branch'].search([], limit=1))
    rider_id = fields.Many2one('panda.rider', string='Rider', tracking=True)
    paystack_reference = fields.Char(readonly=True, copy=False)

    @api.depends('line_ids.subtotal', 'delivery_fee')
    def _compute_amounts(self):
        for rec in self:
            items = sum(rec.line_ids.mapped('subtotal'))
            rec.amount_items = items
            rec.amount_total = items + rec.delivery_fee

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('panda.order') or 'New'
        return super().create(vals_list)

    @api.constrains('delivery_mode', 'pickup_address')
    def _check_address(self):
        for rec in self:
            if rec.delivery_mode in ('pickup_delivery', 'onsite') and not rec.pickup_address:
                raise ValidationError("An address is required for pickup & delivery and on-site orders.")

    # ---- workflow ----
    def _set_state(self, new_state, allowed_from):
        for rec in self:
            if rec.state not in allowed_from:
                raise UserError(f"Order {rec.name} cannot move to '{new_state}' from '{rec.state}'.")
            rec.state = new_state
            msg = CUSTOMER_MESSAGES.get(new_state)
            if msg:
                rec.message_post(body=msg, partner_ids=rec.partner_id.ids, message_type='comment',
                                 subtype_xmlid='mail.mt_comment')
                self.env['panda.push'].notify_partner(
                    rec.partner_id, f'Order {rec.name}', msg, {'order_id': rec.id, 'state': new_state})

    def action_confirm(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError("Add at least one service line before confirming.")
        self._set_state('confirmed', ['draft'])

    def action_pick_up(self):
        self._set_state('picked_up', ['confirmed'])

    def action_start_job(self):
        """On-site services: the cleaner has arrived and started."""
        self._set_state('in_progress', ['confirmed'])

    def action_start_wash(self):
        self._set_state('washing', ['picked_up', 'confirmed'])

    def action_ready(self):
        self._set_state('ready', ['washing'])
        self.machine_ids.write({'state': 'available', 'order_id': False})

    def action_out_for_delivery(self):
        for rec in self:
            if rec.delivery_mode == 'pickup_delivery' and not rec.rider_id:
                raise UserError(f"Assign a rider to {rec.name} before sending it out for delivery.")
        self._set_state('out_for_delivery', ['ready'])

    def action_done(self):
        self._set_state('done', ['ready', 'out_for_delivery', 'in_progress'])
        for rec in self.filtered(lambda r: not r.points_awarded):
            points = int(rec.amount_total // 100)  # 1 point per 100 currency units
            rec.points_awarded = points
            rec.partner_id.sudo().panda_points += points

    def action_cancel(self):
        self._set_state('cancelled', ['draft', 'confirmed'])

    def action_reset_draft(self):
        self.filtered(lambda r: r.state == 'cancelled').write({'state': 'draft'})

    def action_mark_paid(self):
        self.write({'payment_state': 'paid'})

    def action_create_invoice(self):
        self.ensure_one()
        if self.invoice_id:
            raise UserError("An invoice already exists for this order.")
        lines = [(0, 0, {'name': l.service_id.name, 'quantity': l.qty, 'price_unit': l.price_unit})
                 for l in self.line_ids]
        if self.delivery_fee:
            lines.append((0, 0, {'name': 'Pickup & delivery fee', 'quantity': 1, 'price_unit': self.delivery_fee}))
        self.invoice_id = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.partner_id.id,
            'invoice_origin': self.name, 'invoice_line_ids': lines,
        })
        return self.action_open_invoice()

    def action_open_invoice(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.invoice_id.id,
                'view_mode': 'form'}

    # ---- Paystack ----
    def _paystack_secret(self):
        key = self.env['ir.config_parameter'].sudo().get_param('panda_laundry.paystack_secret')
        if not key:
            raise UserError("Online payment is not configured.")
        return key

    def paystack_initialize(self):
        """Start a Paystack transaction; returns (authorization_url, reference)."""
        self.ensure_one()
        if self.payment_state == 'paid':
            raise UserError("This order is already paid.")
        if self.state == 'cancelled':
            raise UserError("This order was cancelled.")
        if not self.partner_id.email:
            raise UserError("The customer needs an email address to pay online.")
        icp = self.env['ir.config_parameter'].sudo()
        callback = icp.get_param('panda_laundry.paystack_callback') or f"{icp.get_param('web.base.url')}/panda/pay/return"
        reference = f"{self.name.replace('/', '-')}-{secrets.token_hex(4)}"
        try:
            resp = requests.post('https://api.paystack.co/transaction/initialize', timeout=15,
                                 headers={'Authorization': f'Bearer {self._paystack_secret()}'}, json={
                                     'email': self.partner_id.email, 'reference': reference,
                                     'amount': int(round(self.amount_total * 100)),
                                     'currency': self.currency_id.name, 'callback_url': callback,
                                     'metadata': {'order_id': self.id, 'order': self.name}})
            body = resp.json()
        except (requests.RequestException, ValueError):
            _logger.exception('Paystack initialize failed')
            raise UserError("Could not reach the payment provider. Please try again.")
        if not resp.ok or not body.get('status'):
            _logger.warning('Paystack initialize rejected: %s', resp.text[:300])
            raise UserError("The payment provider rejected the request.")
        self.write({'paystack_reference': reference, 'payment_method': 'card'})
        return body['data']['authorization_url'], reference

    def paystack_verify(self):
        """Ask Paystack about the latest reference; marks the order paid on success."""
        self.ensure_one()
        if self.payment_state == 'paid' or not self.paystack_reference:
            return self.payment_state == 'paid'
        try:
            resp = requests.get(f'https://api.paystack.co/transaction/verify/{self.paystack_reference}', timeout=15,
                                headers={'Authorization': f'Bearer {self._paystack_secret()}'})
            body = resp.json()
        except (requests.RequestException, ValueError):
            raise UserError("Could not reach the payment provider. Please try again.")
        return bool(resp.ok and body.get('status')) and self._paystack_confirm(body.get('data') or {})

    def _paystack_confirm(self, data):
        """Mark paid only if Paystack says success AND amount/currency match the order."""
        self.ensure_one()
        if data.get('status') != 'success':
            return False
        if data.get('amount') != int(round(self.amount_total * 100)) or data.get('currency') != self.currency_id.name:
            _logger.warning('Paystack amount mismatch on %s: %s', self.name, data)
            return False
        if self.payment_state != 'paid':
            self.payment_state = 'paid'
            self.message_post(body=f"Payment received via Paystack (ref {data.get('reference')}).")
            self.env['panda.push'].notify_partner(self.partner_id, f'Order {self.name}', 'Payment received. Thank you!',
                                                  {'order_id': self.id})
        return True

    # ---- API serialization ----
    def _rider_api(self):
        self.ensure_one()
        if not self.rider_id:
            return None
        data = self.rider_id.to_api()
        # Share live position only while the rider is heading to / from the customer.
        if self.delivery_mode == 'drop_off' or self.state not in ('confirmed', 'out_for_delivery'):
            data['latitude'] = data['longitude'] = data['updated'] = None
        return data

    def to_api(self):
        self.ensure_one()
        labels = dict(STATES)
        return {
            'id': self.id, 'name': self.name, 'state': self.state, 'state_label': labels[self.state],
            'delivery_mode': self.delivery_mode, 'pickup_address': self.pickup_address or '',
            'pickup_datetime': fields.Datetime.to_string(self.pickup_datetime) if self.pickup_datetime else None,
            'notes': self.notes or '', 'delivery_fee': self.delivery_fee, 'amount_total': self.amount_total,
            'payment_method': self.payment_method, 'payment_state': self.payment_state,
            'created': fields.Datetime.to_string(self.create_date),
            'branch': self.branch_id.name or '',
            'rider': self._rider_api(),
            'lines': [{'service': l.service_id.name, 'unit': l.service_id.unit, 'qty': l.qty,
                       'price_unit': l.price_unit, 'subtotal': l.subtotal} for l in self.line_ids],
        }


class PandaOrderLine(models.Model):
    _name = 'panda.order.line'
    _description = 'Panda Order Line'

    order_id = fields.Many2one('panda.order', required=True, ondelete='cascade')
    service_id = fields.Many2one('panda.service', required=True)
    qty = fields.Float(string='Quantity', default=1.0, required=True)
    price_unit = fields.Float(string='Unit Price')
    subtotal = fields.Float(compute='_compute_subtotal', store=True)

    @api.onchange('service_id')
    def _onchange_service(self):
        if self.service_id:
            self.price_unit = self.service_id.price

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('price_unit') and vals.get('service_id'):
                vals['price_unit'] = self.env['panda.service'].browse(vals['service_id']).price
        return super().create(vals_list)

    @api.depends('qty', 'price_unit')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.qty * rec.price_unit

    @api.constrains('qty')
    def _check_qty(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError("Quantity must be greater than zero.")
