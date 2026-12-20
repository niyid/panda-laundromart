from odoo import fields, models


class PandaService(models.Model):
    _name = 'panda.service'
    _description = 'Panda Service (laundry or cleaning)'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    fulfilment = fields.Selection([
        ('facility', 'Done at our facility (we collect & return, or customer drops off)'),
        ('onsite', 'Done at the customer\'s location (we send a cleaner)'),
    ], required=True, default='facility')
    category = fields.Selection([
        ('wash_fold', 'Wash & Fold'),
        ('wash_iron', 'Wash & Iron'),
        ('dry_clean', 'Dry Cleaning'),
        ('iron', 'Ironing Only'),
        ('bedding', 'Bedding & Duvets'),
        ('shoes', 'Shoes & Bags'),
        ('carpet', 'Carpets & Rugs'),
        ('curtains', 'Curtains'),
        ('upholstery', 'Sofas & Upholstery'),
        ('home_clean', 'Home Cleaning'),
        ('deep_clean', 'Deep Cleaning'),
        ('office_clean', 'Office Cleaning'),
        ('special', 'Special Care'),
    ], required=True, default='wash_fold')
    unit = fields.Selection([
        ('kg', 'Per kg'), ('piece', 'Per piece'), ('pair', 'Per pair'), ('room', 'Per room'),
        ('hour', 'Per hour'), ('sqm', 'Per m²'), ('visit', 'Per visit'),
    ], required=True, default='kg')
    price = fields.Float(required=True)
    turnaround_hours = fields.Integer(string='Turnaround (hours)', default=48,
                                      help='For on-site services: how soon we can usually attend.')
    description = fields.Text(translate=True)
    image = fields.Image(max_width=512, max_height=512)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
