from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PandaRider(models.Model):
    _name = 'panda.rider'
    _description = 'Panda Delivery Rider'

    name = fields.Char(required=True)
    user_id = fields.Many2one('res.users', string='Login User', help='The rider signs in to the Panda app with this user.')
    role = fields.Selection([('rider', 'Delivery rider'), ('cleaner', 'Cleaner / field staff')],
                            default='rider', required=True)
    phone = fields.Char()
    branch_id = fields.Many2one('panda.branch')
    state = fields.Selection([('available', 'Available'), ('busy', 'On a job'), ('offline', 'Offline')], default='available')
    latitude = fields.Float(digits=(10, 7), readonly=True)
    longitude = fields.Float(digits=(10, 7), readonly=True)
    location_at = fields.Datetime(string='Location updated', readonly=True)
    active = fields.Boolean(default=True)
    order_ids = fields.One2many('panda.order', 'rider_id')

    @api.constrains('user_id')
    def _check_user_unique(self):
        for rec in self.filtered('user_id'):
            if self.with_context(active_test=False).search_count([('user_id', '=', rec.user_id.id), ('id', '!=', rec.id)]):
                raise ValidationError("This user is already linked to another rider.")

    def to_api(self):
        self.ensure_one()
        return {'name': self.name, 'role': self.role, 'phone': self.phone or '', 'latitude': self.latitude or None,
                'longitude': self.longitude or None,
                'updated': fields.Datetime.to_string(self.location_at) if self.location_at else None}
