{
    'name': 'Social Inbox',
    'version': '1.0.4',
    'author': 'Odoo Mates, leapai.ai',
    'category': 'Marketing',
    'description': 'One inbox in Discuss for the chats of your customers: accounts, contacts, conversations, '
                   'message status, receipts and reactions, ready for any messaging channel and provider.\n\n'
                   'Contact & Support\n'
                   'Location: King Abdulaziz Branch Road, Riyadh, Saudi Arabia\n'
                   'Email: sales@leapai.ai\n'
                   'Phone: +966 53 553 3627\n'
                   'Website: https://leapai.ai\n'
                   'Developer: Abdulkaraim Osman — Tech Manager | Backend Engineer | DevOps Engineer at Bab '
                   'International Corp For Specialized Services\n'
                   'LinkedIn: linkedin.com/in/abdulkaraim-o-385b7a110',
    'summary': 'Social Inbox, Omnichannel Inbox, Customer Chats, Conversations in Discuss, Messaging Base',
    'maintainer': 'leapai.ai',
    'support': 'sales@leapai.ai',
    'website': 'https://leapai.ai',
    'license': 'LGPL-3',
    'depends': ['mail'],
    'data': [
        'security/om_social_groups.xml',
        'security/ir.access.csv',
        'data/ir_cron.xml',
        'wizard/om_social_composer_views.xml',
        'views/om_social_account_views.xml',
        'views/om_social_identity_views.xml',
        'views/om_social_message_views.xml',
        'views/res_partner_views.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'leap_social_base/static/src/**/*',
        ],
        'web.assets_unit_tests': [
            'leap_social_base/static/tests/**/*',
        ],
    },
    'application': True,
    'images': ['static/description/banner.png'],
}
