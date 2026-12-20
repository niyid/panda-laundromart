from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    panda_points = fields.Integer(string='Panda Points', default=0)
    panda_fcm_token = fields.Char(string='Device Push Token', copy=False)
    panda_order_ids = fields.One2many('panda.order', 'partner_id', string='Laundry Orders')
    panda_order_count = fields.Integer(compute='_compute_panda_order_count')

    def _compute_panda_order_count(self):
        data = self.env['panda.order']._read_group([('partner_id', 'in', self.ids)], ['partner_id'], ['__count'])
        counts = {partner.id: count for partner, count in data}
        for rec in self:
            rec.panda_order_count = counts.get(rec.id, 0)

    def action_view_panda_orders(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': 'Laundry Orders', 'res_model': 'panda.order',
            'view_mode': 'list,form', 'domain': [('partner_id', '=', self.id)],
            'context': {'default_partner_id': self.id},
        }
