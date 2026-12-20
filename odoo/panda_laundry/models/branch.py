from odoo import fields, models


class PandaBranch(models.Model):
    _name = 'panda.branch'
    _description = 'Panda Branch'
    _order = 'name'

    name = fields.Char(required=True)
    code = fields.Char()
    address = fields.Text()
    phone = fields.Char()
    active = fields.Boolean(default=True)
    machine_ids = fields.One2many('panda.machine', 'branch_id')
    rider_ids = fields.One2many('panda.rider', 'branch_id')
