{
    'name': 'WhatsApp Connector Server Session',
    'version': '1.0.1',
    'author': 'Odoo Mates, leapai.ai',
    'category': 'Marketing',
    'description': 'Connect a WhatsApp number by scanning a QR code shown directly in Odoo, with no browser '
                   'extension to install: the server itself keeps the WhatsApp Web session (via a local Node.js '
                   'bridge) and sends/receives through it.\n\n'
                   'Important: this uses an unofficial WhatsApp Web client, not the official WhatsApp Business '
                   'API. It is not endorsed by WhatsApp/Meta and the connected number can be banned for '
                   'automation that looks abusive. Use at your own risk; the "WhatsApp Web" (browser extension) '
                   'or "Click to Chat" providers of WhatsApp Connector Base leapai.ai/Web remain the safer options.\n\n'
                   'Contact & Support\n'
                   'Location: King Abdulaziz Branch Road, Riyadh, Saudi Arabia\n'
                   'Email: sales@leapai.ai\n'
                   'Phone: +966 53 553 3627\n'
                   'Website: https://leapai.ai\n'
                   'Developer: Abdulkaraim Osman — Tech Manager | Backend Engineer | DevOps Engineer at Bab '
                   'International Corp For Specialized Services\n'
                   'LinkedIn: linkedin.com/in/abdulkaraim-o-385b7a110',
    'summary': 'WhatsApp QR code in Odoo, no browser extension, server-side session (unofficial, use at your own risk)',
    'maintainer': 'leapai.ai',
    'support': 'sales@leapai.ai',
    'website': 'https://leapai.ai',
    'license': 'LGPL-3',
    'depends': ['leap_whatsapp_base'],
    'data': [
        'data/ir_cron.xml',
        'views/om_social_account_views.xml',
    ],
    'application': False,
}
