{
    'name': 'Panda Laundromart',
    'version': '20.0.1.0.0',
    'category': 'Services',
    'summary': 'Laundromat operations backend with a REST API for the Panda Android app',
    'description': 'Services & pricing, customer orders, pickup/delivery tracking, machines, '
                   'loyalty points, invoicing and a token-secured REST API for the Panda mobile app.',
    'author': 'Panda Laundromart',
    'depends': ['base', 'mail', 'account'],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/sequence_data.xml',
        'data/service_data.xml',
        'views/service_views.xml',
        'views/order_views.xml',
        'views/machine_views.xml',
        'views/partner_views.xml',
        'views/menus.xml',
    ],
    'icon': '/panda_laundry/static/description/icon.png',
    'application': True,
    'license': 'LGPL-3',
}
