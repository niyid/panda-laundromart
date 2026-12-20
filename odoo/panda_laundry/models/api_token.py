import hashlib
import secrets

from odoo import api, fields, models


class PandaApiToken(models.Model):
    _name = 'panda.api.token'
    _description = 'Panda Mobile API Token'

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade', index=True)
    key_hash = fields.Char(required=True, index=True)
    device = fields.Char()

    @api.model
    def _hash(self, token):
        return hashlib.sha256(token.encode()).hexdigest()

    @api.model
    def _issue(self, user, device=None):
        """Create a token and return the plaintext (only stored hashed)."""
        token = secrets.token_urlsafe(32)
        self.sudo().create({'user_id': user.id, 'key_hash': self._hash(token), 'device': device})
        return token

    @api.model
    def _resolve(self, token):
        if not token:
            return self.browse()
        return self.sudo().search([('key_hash', '=', self._hash(token))], limit=1)
