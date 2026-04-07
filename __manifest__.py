# -*- coding: utf-8 -*-
{
    'name': 'BOXO Return',
    'version': '18.0.1.0.1',
    'category': 'Website/eCommerce',
    'summary': 'Reusable and disposable packaging options with BOXO Return integration for Odoo eCommerce',
    'description': ' ', # Non-empty string to avoid loading the README file.
    'author': 'BOXO',
    'maintainer': 'BlueZebra BV',
    'website': 'https://boxo.nu/',
    'license': 'LGPL-3',
    'depends': ['website_sale', 'delivery', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        'data/boxo_data.xml',
        'data/mail_template_data.xml',
        'data/cron_data.xml',
        'views/res_config_settings_views.xml',
        'views/delivery_carrier_views.xml',  # Loads only if delivery module exists
        'views/sale_order_views.xml',
        'views/stock_picking_views.xml',
        'views/website_sale_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'boxo_return/static/src/scss/boxo_checkout.scss',
            'boxo_return/static/src/js/boxo_checkout.js',
        ],
    },
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
}
