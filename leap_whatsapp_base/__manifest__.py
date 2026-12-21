{
    'name': 'WhatsApp Connector Base leapai.ai',
    'version': '2.0.6',
    'author': 'Odoo Mates, leapai.ai',
    'category': 'Marketing',
    'description': 'WhatsApp in the Social Inbox: templates, composer and messages for any document, ready for any '
                   'WhatsApp provider.\n\n'
                   'Contact & Support\n'
                   'Location: King Abdulaziz Branch Road, Riyadh, Saudi Arabia\n'
                   'Email: sales@leapai.ai\n'
                   'Phone: +966 53 553 3627\n'
                   'Website: https://leapai.ai\n'
                   'Developer: Abdulkaraim Osman — Tech Manager | Backend Engineer | DevOps Engineer at Bab '
                   'International Corp For Specialized Services\n'
                   'LinkedIn: linkedin.com/in/abdulkaraim-o-385b7a110',
    'summary': 'WhatsApp, WhatsApp Templates, Send WhatsApp, WhatsApp Message Log, Click to Chat',
    'maintainer': 'leapai.ai',
    'support': 'sales@leapai.ai',
    'website': 'https://leapai.ai',
    'license': 'LGPL-3',
    'depends': ['leap_social_base', 'phone_validation'],
    'data': [
        'security/om_whatsapp_groups.xml',
        'security/ir.access.csv',
        'wizard/om_whatsapp_composer_views.xml',
        'views/om_whatsapp_template_views.xml',
        'views/om_whatsapp_dashboard_views.xml',
        'views/om_social_account_views.xml',
        'views/res_partner_views.xml',
        'views/ir_actions_server_views.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'leap_whatsapp_base/static/src/**/*',
        ],
        'web.assets_unit_tests': [
            'leap_whatsapp_base/static/tests/**/*',
        ],
    },
    'demo': [
        'demo/om_whatsapp_demo.xml',
    ],
    'application': True,
    'images': ['static/description/banner.gif'],
}
