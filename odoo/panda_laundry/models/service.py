from odoo import fields, models


class PandaService(models.Model):
    _name = 'panda.service'
    _description = 'Panda Laundry Service'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    category = fields.Selection([
        ('wash_fold', 'Wash & Fold'),
        ('wash_iron', 'Wash & Iron'),
        ('dry_clean', 'Dry Cleaning'),
        ('iron', 'Ironing Only'),
        ('bedding', 'Bedding & Duvets'),
        ('special', 'Special Care'),
    ], required=True, default='wash_fold')
    unit = fields.Selection([('kg', 'Per kg'), ('piece', 'Per piece')], required=True, default='kg')
    price = fields.Float(required=True)
    turnaround_hours = fields.Integer(string='Turnaround (hours)', default=48)
    description = fields.Text(translate=True)
    image = fields.Image(max_width=512, max_height=512)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
