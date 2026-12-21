{
    'name': 'WhatsApp Connector Web',
    'version': '2.0.4',
    'author': 'Odoo Mates, leapai.ai',
    'category': 'Marketing',
    'description': 'Send WhatsApp messages and PDFs from Odoo through WhatsApp Web, open in another tab, with the '
                   'browser extension.\n\n'
                   'Contact & Support\n'
                   'Location: King Abdulaziz Branch Road, Riyadh, Saudi Arabia\n'
                   'Email: sales@leapai.ai\n'
                   'Phone: +966 53 553 3627\n'
                   'Website: https://leapai.ai\n'
                   'Developer: Abdulkaraim Osman — Tech Manager | Backend Engineer | DevOps Engineer at Bab '
                   'International Corp For Specialized Services\n'
                   'LinkedIn: linkedin.com/in/abdulkaraim-o-385b7a110',
    'summary': 'WhatsApp Web, Send WhatsApp from Odoo, WhatsApp PDF, WhatsApp Invoice, WhatsApp without API',
    'maintainer': 'leapai.ai',
    'support': 'sales@leapai.ai',
    'website': 'https://leapai.ai',
    'license': 'LGPL-3',
    'depends': ['leap_whatsapp_base'],
    'data': [
        'views/om_whatsapp_account_views.xml',
    ],
    'demo': [
        'demo/om_whatsapp_web_demo.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'leap_whatsapp_web/static/src/**/*',
        ],
        'web.assets_unit_tests': [
            'leap_whatsapp_web/static/tests/**/*',
        ],
    },
    'images': ['static/description/banner.gif'],
}
