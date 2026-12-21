import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class OmWhatsappNodeController(http.Controller):

    @http.route('/leap_whatsapp_node/webhook', type='http', methods=['POST'], auth='public', csrf=False)
    def webhook(self):
        """ Called by the local Node bridge: a QR code, a status change, or
        an item to record (message, reaction, status ack) exactly as
        ``leap_whatsapp_base``'s ``_om_whatsapp_receive_item`` already expects
        it from the browser-extension path.

        The bridge calls back through Odoo's own public base URL (loopback
        to the main HTTP port is not reachable here), so it goes out to the
        internet and back through Odoo.sh's proxy: the apparent source IP is
        not a trustworthy signal in that round trip. The per-account random
        secret below is the real boundary - same reasoning most webhook
        providers (Stripe...) use a signing secret rather than an IP
        allowlist. """
        data = request.get_json_data() or {}
        account = request.env['om.social.account'].sudo().browse(data.get('account_id')).exists()
        if not account or account.provider != 'node':
            return request.make_json_response({'ok': False, 'error': 'unknown account'})
        try:
            expected = account._om_social_secret('webhook')
        except Exception:
            _logger.warning("WhatsApp server bridge webhook: could not read the secret of %s", account)
            expected = False
        if not expected or expected != data.get('secret'):
            return request.make_json_response({'ok': False, 'error': 'bad secret'}, status=403)
        item = data.get('item') or {}
        if item.get('kind') in ('qr', 'session'):
            # our own session-lifecycle events (QR code, connecting/connected/disconnected)
            account._om_whatsapp_node_apply_status(item)
        else:
            # a WhatsApp item proper (message, reaction, or a message's delivery/read status):
            # the exact contract leap_whatsapp_base already handles for the browser-extension path
            account._om_whatsapp_receive_item(item)
        return request.make_json_response({'ok': True})
