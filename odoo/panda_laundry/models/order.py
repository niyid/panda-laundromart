from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

STATES = [
    ('draft', 'Requested'),
    ('confirmed', 'Confirmed'),
    ('picked_up', 'Picked Up'),
    ('washing', 'Washing'),
    ('ready', 'Ready'),
    ('out_for_delivery', 'Out for Delivery'),
    ('done', 'Completed'),
    ('cancelled', 'Cancelled'),
]
CUSTOMER_MESSAGES = {
    'confirmed': 'Your order has been confirmed.',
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
            if rec.delivery_mode == 'pickup_delivery' and not rec.pickup_address:
                raise ValidationError("A pickup address is required for pickup & delivery orders.")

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

    def action_confirm(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError("Add at least one service line before confirming.")
        self._set_state('confirmed', ['draft'])

    def action_pick_up(self):
        self._set_state('picked_up', ['confirmed'])

    def action_start_wash(self):
        self._set_state('washing', ['picked_up', 'confirmed'])

    def action_ready(self):
        self._set_state('ready', ['washing'])
        self.machine_ids.write({'state': 'available', 'order_id': False})

    def action_out_for_delivery(self):
        self._set_state('out_for_delivery', ['ready'])

    def action_done(self):
        self._set_state('done', ['ready', 'out_for_delivery'])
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

    # ---- API serialization ----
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
