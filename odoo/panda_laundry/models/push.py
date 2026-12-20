"""Firebase Cloud Messaging (HTTP v1) sender with no extra dependencies.

Config: system parameter `panda_laundry.fcm_service_account` = the full service-account JSON
downloaded from Firebase console (Project settings -> Service accounts).
"""
import base64
import json
import logging
import time

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from odoo import api, models

_logger = logging.getLogger(__name__)
_CACHE = {'token': None, 'exp': 0, 'sub': None}


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=')


def _access_token(sa):
    now = int(time.time())
    if _CACHE['token'] and _CACHE['sub'] == sa['client_email'] and _CACHE['exp'] - 60 > now:
        return _CACHE['token']
    header = _b64(json.dumps({'alg': 'RS256', 'typ': 'JWT'}).encode())
    claim = _b64(json.dumps({
        'iss': sa['client_email'], 'scope': 'https://www.googleapis.com/auth/firebase.messaging',
        'aud': 'https://oauth2.googleapis.com/token', 'iat': now, 'exp': now + 3600}).encode())
    signing = header + b'.' + claim
    key = serialization.load_pem_private_key(sa['private_key'].encode(), password=None)
    signature = key.sign(signing, padding.PKCS1v15(), hashes.SHA256())
    resp = requests.post('https://oauth2.googleapis.com/token', timeout=10, data={
        'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer',
        'assertion': (signing + b'.' + _b64(signature)).decode()})
    resp.raise_for_status()
    body = resp.json()
    _CACHE.update(token=body['access_token'], exp=now + int(body.get('expires_in', 3600)), sub=sa['client_email'])
    return _CACHE['token']


class PandaPush(models.AbstractModel):
    _name = 'panda.push'
    _description = 'Panda push notifications'

    @api.model
    def notify_partner(self, partner, title, body, data=None):
        """Queue a push for after the transaction commits; never raises."""
        token = partner.sudo().panda_fcm_token
        raw = self.env['ir.config_parameter'].sudo().get_param('panda_laundry.fcm_service_account')
        if not token or not raw:
            return
        try:
            sa = json.loads(raw)
        except ValueError:
            _logger.warning('panda_laundry.fcm_service_account is not valid JSON')
            return
        message = {'message': {'token': token, 'notification': {'title': title, 'body': body},
                               'data': {k: str(v) for k, v in (data or {}).items()}}}

        def _send():
            try:
                resp = requests.post(
                    f"https://fcm.googleapis.com/v1/projects/{sa['project_id']}/messages:send",
                    headers={'Authorization': f'Bearer {_access_token(sa)}'}, json=message, timeout=10)
                if not resp.ok:
                    _logger.warning('FCM push failed (%s): %s', resp.status_code, resp.text[:300])
            except Exception:  # push must never break order processing
                _logger.exception('FCM push error')

        self.env.cr.postcommit.add(_send)
