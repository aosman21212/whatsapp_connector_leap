'use strict';

/**
 * Local-only HTTP bridge between Odoo (the leap_whatsapp_node module) and a
 * server-side WhatsApp Web session (Baileys, unofficial WhatsApp protocol
 * client - no browser needed). Spawned and supervised by the
 * `_cron_om_whatsapp_node_watchdog` cron of om.social.account; listens on
 * 127.0.0.1 only, never exposed publicly.
 *
 * One Baileys socket per Odoo om.social.account id, multiplexed in this one
 * process. Events (QR code, connection status, incoming messages/acks) are
 * pushed to Odoo's webhook as they happen; Odoo calls back here to start a
 * session, send a message, or log out.
 */

const fs = require('fs/promises');
const http = require('http');
const path = require('path');
const QRCode = require('qrcode');
const {
    default: makeWASocket,
    useMultiFileAuthState,
    DisconnectReason,
    downloadMediaMessage,
} = require('@whiskeysockets/baileys');

const PORT = Number(process.env.OM_WHATSAPP_NODE_PORT || 8934);
// session credentials: next to this script, but never committed (see .gitignore)
const SESSIONS_ROOT = path.join(__dirname, '.sessions');

// accountId (number) -> { sock, status, qr, me, secret, webhookUrl }
const sessions = new Map();

function sessionState(id) {
    let session = sessions.get(id);
    if (!session) {
        session = { sock: null, status: 'disconnected', qr: null, me: null, secret: null, webhookUrl: null };
        sessions.set(id, session);
    }
    return session;
}

async function pushToOdoo(id, item) {
    const session = sessions.get(id);
    if (!session?.webhookUrl || !session?.secret) {
        return;
    }
    try {
        const response = await fetch(session.webhookUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ account_id: id, secret: session.secret, item }),
        });
        if (!response.ok) {
            console.error(`[${id}] Odoo's webhook refused the push (${response.status}):`, await response.text());
        }
    } catch (error) {
        console.error(`[${id}] could not reach Odoo's webhook:`, error.message);
    }
}

function extractText(message) {
    if (!message) {
        return '';
    }
    return (
        message.conversation
        || message.extendedTextMessage?.text
        || message.imageMessage?.caption
        || message.videoMessage?.caption
        || message.documentMessage?.caption
        || ''
    );
}

/** The kind of a media message and its submessage, or null for plain text. */
function mediaInfo(message) {
    if (!message) {
        return null;
    }
    if (message.imageMessage) {
        return { type: 'image', sub: message.imageMessage, name: 'image.jpg' };
    }
    if (message.videoMessage) {
        return { type: 'video', sub: message.videoMessage, name: 'video.mp4' };
    }
    if (message.documentMessage) {
        return { type: 'document', sub: message.documentMessage, name: message.documentMessage.fileName || 'document' };
    }
    if (message.stickerMessage) {
        return { type: 'sticker', sub: message.stickerMessage, name: 'sticker.webp' };
    }
    if (message.audioMessage) {
        return {
            type: message.audioMessage.ptt ? 'ptt' : 'audio',
            sub: message.audioMessage,
            name: message.audioMessage.ptt ? 'voice.ogg' : 'audio.ogg',
        };
    }
    return null;
}

/** Baileys ack codes (WAMessageStatus) -> the status Odoo's ITEM_STATUS expects. */
function ackToStatus(ack) {
    return { 2: 'delivered', 3: 'delivered', 4: 'read', 5: 'read' }[ack] || null;
}

async function handleIncomingMessage(id, msg) {
    if (!msg.message || msg.key.remoteJid === 'status@broadcast') {
        return;
    }
    const phone = (msg.key.remoteJid || '').split('@')[0];
    const content = msg.message;
    const quoted = content.extendedTextMessage?.contextInfo?.stanzaId
        || content.imageMessage?.contextInfo?.stanzaId
        || content.videoMessage?.contextInfo?.stanzaId
        || content.documentMessage?.contextInfo?.stanzaId
        || null;
    const item = {
        kind: 'message',
        phone,
        id: msg.key.id,
        from_me: !!msg.key.fromMe,
        name: msg.pushName || false,
        body: extractText(content),
        quoted_id: quoted,
    };
    const media = mediaInfo(content);
    if (media) {
        item.type = media.type;
        try {
            const buffer = await downloadMediaMessage(msg, 'buffer', {});
            item.media = { name: media.sub.fileName || media.name, data: buffer.toString('base64') };
        } catch (error) {
            item.media_error = error.message;
        }
    }
    await pushToOdoo(id, item);
}

async function startSession(id, secret, webhookUrl) {
    const session = sessionState(id);
    session.secret = secret;
    session.webhookUrl = webhookUrl;
    if (session.sock) {
        return { status: session.status, qr: session.qr, me: session.me };
    }
    session.status = 'connecting';
    const authDir = path.join(SESSIONS_ROOT, String(id));
    const { state, saveCreds } = await useMultiFileAuthState(authDir);
    const sock = makeWASocket({ auth: state });
    session.sock = sock;

    sock.ev.on('creds.update', saveCreds);

    sock.ev.on('connection.update', async (update) => {
        if (update.qr) {
            try {
                const dataUrl = await QRCode.toDataURL(update.qr, { margin: 1, width: 300 });
                session.qr = dataUrl.split(',')[1]; // strip the "data:image/png;base64," prefix
                session.status = 'qr';
                pushToOdoo(id, { kind: 'qr', status: 'qr', qr: session.qr });
            } catch (error) {
                console.error(`[${id}] could not render the QR code:`, error.message);
            }
        }
        if (update.connection === 'open') {
            session.status = 'connected';
            session.qr = null;
            session.me = sock.user?.id ? sock.user.id.split(':')[0].split('@')[0] : null;
            // 'session': our own connection-lifecycle event, not a WhatsApp message status (that's 'status', below)
            pushToOdoo(id, { kind: 'session', status: 'connected', qr: false, me: session.me });
        }
        if (update.connection === 'close') {
            const code = update.lastDisconnect?.error?.output?.statusCode;
            const loggedOut = code === DisconnectReason.loggedOut;
            session.sock = null;
            session.status = 'disconnected';
            session.qr = null;
            pushToOdoo(id, { kind: 'session', status: 'disconnected', qr: false });
            if (!loggedOut) {
                // the phone or the network dropped: reconnect with the same credentials
                setTimeout(() => {
                    startSession(id, session.secret, session.webhookUrl).catch((error) => {
                        console.error(`[${id}] reconnect failed:`, error.message);
                    });
                }, 3000);
            }
        }
    });

    sock.ev.on('messages.upsert', async ({ messages, type }) => {
        if (type !== 'notify') {
            return;
        }
        for (const msg of messages) {
            try {
                await handleIncomingMessage(id, msg);
            } catch (error) {
                console.error(`[${id}] could not record a message:`, error.message);
            }
        }
    });

    sock.ev.on('messages.update', (updates) => {
        for (const { key, update } of updates) {
            const status = ackToStatus(update.status);
            if (status) {
                pushToOdoo(id, { kind: 'status', id: key.id, status });
            }
        }
    });

    return { status: session.status, qr: session.qr, me: session.me };
}

async function sendMessage(id, { phone, body, attachments }) {
    const session = sessions.get(id);
    if (!session?.sock || session.status !== 'connected') {
        return { ok: false, error: 'This WhatsApp session is not connected yet: scan the QR code first.' };
    }
    const jid = `${String(phone || '').replace(/\D/g, '')}@s.whatsapp.net`;
    const [first] = attachments || [];
    let content;
    if (first) {
        const buffer = Buffer.from(first.data, 'base64');
        const mimetype = first.mimetype || 'application/octet-stream';
        if (mimetype.startsWith('image/')) {
            content = { image: buffer, caption: body || undefined, mimetype };
        } else if (mimetype.startsWith('video/')) {
            content = { video: buffer, caption: body || undefined, mimetype };
        } else {
            content = { document: buffer, fileName: first.name, mimetype, caption: body || undefined };
        }
    } else {
        content = { text: body || '' };
    }
    try {
        const sent = await session.sock.sendMessage(jid, content);
        return { ok: true, id: sent?.key?.id };
    } catch (error) {
        return { ok: false, error: error.message };
    }
}

async function logout(id) {
    const session = sessions.get(id);
    if (session?.sock) {
        try {
            await session.sock.logout();
        } catch (error) {
            // already gone: nothing to do
        }
    }
    sessions.delete(id);
    // a real log out means the next start() is a clean slate: no stale credentials to resume from,
    // or Baileys may try to reconnect with them instead of handing out a fresh QR code
    await fs.rm(path.join(SESSIONS_ROOT, String(id)), { recursive: true, force: true }).catch(() => {});
}

// ------------------------------------------------------------
// tiny HTTP server, localhost only
// ------------------------------------------------------------

function readJson(req) {
    return new Promise((resolve, reject) => {
        let body = '';
        req.on('data', (chunk) => { body += chunk; });
        req.on('end', () => {
            try {
                resolve(body ? JSON.parse(body) : {});
            } catch (error) {
                reject(error);
            }
        });
        req.on('error', reject);
    });
}

function send(res, code, payload) {
    const body = JSON.stringify(payload);
    res.writeHead(code, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) });
    res.end(body);
}

const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1');
    const parts = url.pathname.split('/').filter(Boolean); // ['session', '<id>', 'start'] or ['ping']

    try {
        if (parts[0] === 'ping') {
            return send(res, 200, { ok: true });
        }
        if (parts[0] === 'session' && parts[1]) {
            const id = Number(parts[1]);
            const action = parts[2];
            if (action === 'start' && req.method === 'POST') {
                const { secret, webhook_url: webhookUrl } = await readJson(req);
                return send(res, 200, await startSession(id, secret, webhookUrl));
            }
            if (action === 'status' && req.method === 'GET') {
                const session = sessionState(id);
                return send(res, 200, { status: session.status, qr: session.qr, me: session.me });
            }
            if (action === 'send' && req.method === 'POST') {
                return send(res, 200, await sendMessage(id, await readJson(req)));
            }
            if (action === 'logout' && req.method === 'POST') {
                await logout(id);
                return send(res, 200, { ok: true });
            }
        }
    } catch (error) {
        console.error('request failed:', error);
        return send(res, 500, { ok: false, error: error.message });
    }
    send(res, 404, { ok: false, error: 'not found' });
});

server.listen(PORT, '127.0.0.1', () => {
    console.log(`leap_whatsapp_node bridge listening on 127.0.0.1:${PORT}`);
});
