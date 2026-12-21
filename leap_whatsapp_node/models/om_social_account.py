import base64
import fcntl
import json
import logging
import os
import resource
import subprocess
import urllib.error
import urllib.request
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.modules.module import get_module_path
from odoo.tools import config

_logger = logging.getLogger(__name__)

# the Node bridge listens on this port, on this machine only (never exposed publicly)
BRIDGE_PORT = 8934
BRIDGE_TIMEOUT = 8
# one watchdog tick at a time across every cron worker of this build
LOCK_PATH = os.path.join(config['data_dir'], 'leap_whatsapp_node', 'watchdog.lock')
LOG_PATH = os.path.join(config['data_dir'], 'leap_whatsapp_node', 'bridge.log')
BRIDGE_DIR = os.path.join(get_module_path('leap_whatsapp_node'), 'bridge')


def _lift_memory_limit():
    """ Run in the forked child only, before it execs into ``node``: raise its
    own RLIMIT_AS back to the hard limit (soft limits may always be raised up
    to the hard one; it is -1/unlimited here), undoing the Odoo worker's own
    ``--limit-memory-soft`` cap that it would otherwise inherit. """
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if soft != resource.RLIM_INFINITY:
        resource.setrlimit(resource.RLIMIT_AS, (hard, hard))


class OmSocialAccount(models.Model):
    """ A WhatsApp number connected by a WhatsApp Web session the server
    itself keeps (a local Node.js bridge, not the user's browser): scan the
    QR code shown on the account and it sends/receives by itself from then
    on. Unofficial: see the module description for the risk this carries. """
    _inherit = 'om.social.account'

    provider = fields.Selection(selection_add=[('node', 'WhatsApp QR (Server)')], ondelete={'node': 'set default'})
    webhook_encrypted = fields.Char()
    om_whatsapp_node_status = fields.Selection([
        ('disconnected', 'Not Connected'),
        ('connecting', 'Connecting'),
        ('qr', 'Scan the QR Code'),
        ('connected', 'Connected'),
    ], 'Server Session', default='disconnected', copy=False, readonly=True)
    om_whatsapp_node_qr = fields.Binary('QR Code', copy=False, readonly=True, attachment=False)
    om_whatsapp_node_me = fields.Char('Linked Number', copy=False, readonly=True)
    om_whatsapp_node_seen = fields.Datetime('Last Connected (Server Session)', copy=False, readonly=True)

    @api.depends('provider')
    def _compute_capabilities(self):
        super()._compute_capabilities()
        for account in self.filtered(lambda a: a.provider == 'node'):
            # a server session has none of the single-tab/single-user throttling WhatsApp Web (browser) works around
            account.can_send_files = True
            account.can_send_batch = True
            account.can_send_unattended = True

    @api.depends('provider', 'om_whatsapp_node_status')
    def _compute_connection_status(self):
        super()._compute_connection_status()
        for account in self.filtered(lambda a: a.provider == 'node'):
            account.connection_status = (
                'connected' if account.om_whatsapp_node_status == 'connected' else 'disconnected')

    # ------------------------------------------------------------
    # BRIDGE: a small HTTP call to the Node sidecar on this machine
    # ------------------------------------------------------------

    def _om_whatsapp_node_request(self, method, path, payload=None):
        """ Call the local Node bridge; raises a UserError the user can retry
        when it is not answering (the watchdog cron (re)starts it by
        itself within a minute). """
        url = f'http://127.0.0.1:{BRIDGE_PORT}{path}'
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(
            url, data=data, method=method, headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=BRIDGE_TIMEOUT) as response:
                return json.loads(response.read() or b'{}')
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
            _logger.warning("WhatsApp server bridge not reachable (%s %s): %s", method, path, error)
            raise UserError(_(
                "The WhatsApp server session is not running yet: it starts by itself within a minute of this "
                "account being used, so try again shortly."
            )) from error

    def _om_whatsapp_node_webhook_secret(self):
        self.ensure_one()
        try:
            secret = self._om_social_secret('webhook')
        except Exception:
            secret = False
        if not secret:
            secret = uuid.uuid4().hex
            self._om_social_secret_set('webhook', secret)
        return secret

    def action_om_whatsapp_node_start(self):
        self.ensure_one()
        base_url = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        answer = self._om_whatsapp_node_request('POST', f'/session/{self.id}/start', {
            'secret': self._om_whatsapp_node_webhook_secret(),
            'webhook_url': f'{base_url}/leap_whatsapp_node/webhook',
        })
        self._om_whatsapp_node_apply_status(answer)

    def action_om_whatsapp_node_logout(self):
        self.ensure_one()
        self._om_whatsapp_node_request('POST', f'/session/{self.id}/logout')
        self.sudo().write({
            'om_whatsapp_node_status': 'disconnected', 'om_whatsapp_node_qr': False, 'om_whatsapp_node_me': False,
        })

    def action_om_whatsapp_node_refresh(self):
        self.ensure_one()
        answer = self._om_whatsapp_node_request('GET', f'/session/{self.id}/status')
        self._om_whatsapp_node_apply_status(answer)

    def _om_whatsapp_node_apply_status(self, answer):
        """ Record what the bridge (directly, or through the webhook) says
        about this session: status, QR code, and the number once linked. """
        self.ensure_one()
        values = {}
        if answer.get('status'):
            values['om_whatsapp_node_status'] = answer['status']
        if 'qr' in answer:
            values['om_whatsapp_node_qr'] = answer['qr'] or False
        if 'me' in answer:
            values['om_whatsapp_node_me'] = answer['me'] or False
        if answer.get('status') == 'connected':
            values['om_whatsapp_node_seen'] = fields.Datetime.now()
        if values:
            self.sudo().write(values)

    # ------------------------------------------------------------
    # SENDING
    # ------------------------------------------------------------

    def _om_social_send_node(self, notifications):
        self.ensure_one()
        for notification in notifications:
            message = notification.mail_message_id
            attachments = [
                {'name': attachment.name, 'mimetype': attachment.mimetype,
                 'data': base64.b64encode(attachment.raw or b'').decode()}
                for attachment in message.attachment_ids
            ]
            try:
                answer = self._om_whatsapp_node_request('POST', f'/session/{self.id}/send', {
                    'phone': notification.om_social_address,
                    'body': message._om_social_text(),
                    'attachments': attachments,
                })
            except UserError as error:
                notification._om_social_set_status('failed', str(error))
                continue
            if answer.get('ok'):
                notification._om_social_set_status('sent')
            else:
                notification._om_social_set_status('failed', answer.get('error') or _("WhatsApp did not take it."))
        return None

    # ------------------------------------------------------------
    # WATCHDOG: keeps the bridge process running (first use of subprocess
    # supervision in this codebase - locked so only one worker spawns it)
    # ------------------------------------------------------------

    @api.model
    def _cron_om_whatsapp_node_watchdog(self):
        if not self.search_count([('provider', '=', 'node')], limit=1):
            return  # nothing uses this provider: don't spawn anything
        os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
        with open(LOCK_PATH, 'w') as lock_file:
            try:
                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return  # another worker is already handling it
            try:
                self._om_whatsapp_node_ensure_running()
            finally:
                fcntl.flock(lock_file, fcntl.LOCK_UN)

    def _om_whatsapp_node_ping(self):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{BRIDGE_PORT}/ping', timeout=2)
            return True
        except Exception:
            return False

    def _om_whatsapp_node_ensure_running(self):
        if self._om_whatsapp_node_ping():
            return
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        node_modules = os.path.join(BRIDGE_DIR, 'node_modules')
        with open(LOG_PATH, 'a') as log:
            if not os.path.isdir(node_modules):
                _logger.info("WhatsApp server bridge: installing its Node dependencies (first run)...")
                subprocess.run(
                    ['npm', 'install', '--omit=dev'], cwd=BRIDGE_DIR, stdout=log, stderr=log, check=False,
                    preexec_fn=_lift_memory_limit)
            _logger.info("WhatsApp server bridge: starting...")
            subprocess.Popen(
                ['node', 'server.js'], cwd=BRIDGE_DIR, stdout=log, stderr=log, start_new_session=True,
                env={**os.environ, 'OM_WHATSAPP_NODE_PORT': str(BRIDGE_PORT)},
                # an Odoo worker caps its own RLIMIT_AS (--limit-memory-soft): lift it back up for the
                # child only, or Node's WASM engine (used by Baileys for crypto) fails to reserve memory
                preexec_fn=_lift_memory_limit,
            )
