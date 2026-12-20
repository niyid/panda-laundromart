from odoo import fields, models


class PandaMachine(models.Model):
    _name = 'panda.machine'
    _description = 'Washer / Dryer'

    name = fields.Char(required=True)
    machine_type = fields.Selection([('washer', 'Washer'), ('dryer', 'Dryer')], required=True, default='washer')
    capacity_kg = fields.Float(string='Capacity (kg)')
    state = fields.Selection([
        ('available', 'Available'), ('busy', 'In use'), ('maintenance', 'Maintenance'),
    ], default='available', required=True)
    order_id = fields.Many2one('panda.order', string='Current Order')
    branch_id = fields.Many2one('panda.branch')
    note = fields.Text()
