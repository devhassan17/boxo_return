# -*- coding: utf-8 -*-

from odoo import api, models, fields


class Website(models.Model):
    _inherit = 'website'

    def _default_boxo_deposit_product(self):
        """Get default deposit product"""
        return self.env.ref('boxo_return.product_product_boxo_deposit', raise_if_not_found=False)

    def _default_boxo_disposable_product(self):
        """Get default disposable product"""
        return self.env.ref('boxo_return.product_product_boxo_disposable', raise_if_not_found=False)

    def _default_boxo_instruction_email_template(self):
        """Get default email template"""
        return self.env.ref('boxo_return.email_template_boxo_reusable_instructions', raise_if_not_found=False)

    def _default_boxo_countries(self):
        """Get default countries (Netherlands)"""
        return self.env['res.country'].search([('code', '=', 'NL')], limit=1)

    boxo_enabled = fields.Boolean(string='Enable BOXO Return', default=False, help='Enable BOXO Return packaging options on this website')

    # Geographic Configuration
    boxo_country_ids = fields.Many2many(
        'res.country',
        'boxo_country_website_rel',
        'website_id',
        'country_id',
        string='Allowed Countries',
        default=_default_boxo_countries,
        help='Countries where BOXO Return is available. Leave empty to allow all countries.'
    )

    # Test Mode
    boxo_test_mode = fields.Boolean(
        string='Test Mode',
        default=False,
        help='Enable test mode to skip API postcode validation. BOXO will be available for all postcodes. '
             'Use this for testing purposes only.'
    )

    # API Configuration
    boxo_api_key = fields.Char(
        string='BOXO API Key',
        help='API key for authenticating with BOXO API (sent as X-Api-Key header)'
    )
    boxo_api_url = fields.Char(
        string='BOXO API URL',
        default='https://api.boxo.nu',
        help='BOXO API base URL'
    )

    # Default Packaging Selection
    boxo_default_packaging = fields.Selection(
        [
            # ('none', 'No Preference'),  # Temporarily hidden from UI, but kept in code
            ('reusable', 'Reusable'),
            ('disposable', 'Disposable')
        ],
        string='Default Packaging Type',
        default='reusable',  # Changed default from 'none' to 'reusable'
        help='Default packaging type pre-selected at checkout'
    )

    # Deposit Configuration
    boxo_deposit_amount = fields.Float(string='Reusable Packaging Deposit', default=3.95, help='Deposit amount for reusable packaging (no VAT)')
    
    boxo_deposit_product_id = fields.Many2one(
        'product.product',
        string='Deposit Product',
        default=_default_boxo_deposit_product,
        help='Product used for deposit line items'
    )

    # Disposable Surcharge Configuration
    boxo_disposable_surcharge_enabled = fields.Boolean(
        string='Enable Disposable Surcharge',
        default=False,
        help='Add a surcharge for disposable packaging'
    )

    boxo_disposable_surcharge_amount = fields.Float(
        string='Disposable Surcharge Amount',
        default=0.25,
        help='Surcharge amount for disposable packaging (with VAT)'
    )

    boxo_disposable_product_id = fields.Many2one(
        'product.product',
        string='Disposable Surcharge Product',
        default=_default_boxo_disposable_product,
        help='Product used for disposable surcharge line items'
    )

    # Product Eligibility Configuration
    boxo_product_allow_mode = fields.Selection(
        [
            ('all', 'All products allowed'),
            ('exclude', 'All except selected products'),
            ('include', 'Only selected products')
        ],
        string='Product Eligibility Mode',
        default='all',
        help='Control which products can be shipped in reusable packaging'
    )

    boxo_excluded_product_ids = fields.Many2many(
        'product.product',
        'boxo_excluded_product_website_rel',
        'website_id',
        'product_id',
        string='Excluded Products',
        help='Products that cannot be shipped in reusable packaging'
    )

    boxo_included_product_ids = fields.Many2many(
        'product.product',
        'boxo_included_product_website_rel',
        'website_id',
        'product_id',
        string='Included Products',
        help='Products that can be shipped in reusable packaging'
    )

    # Maximum Products Configuration
    boxo_max_products = fields.Integer(
        string='Max Products for Reusable Packaging',
        default=5,
        help='Maximum total quantity of items allowed in reusable packaging'
    )

    # UI Customization
    boxo_info_tooltip = fields.Char(
        string='Info Tooltip',
        translate=True,
        help='Tooltip text shown when hovering over the info icon'
    )

    boxo_info_url = fields.Char(
        string='Info Page URL',
        help='URL for the information page (leave empty to disable the clickable link)'
    )

    # Email Configuration
    boxo_instruction_email_template_id = fields.Many2one(
        'mail.template',
        string='Instruction Email Template',
        default=_default_boxo_instruction_email_template,
        help='Email template sent to customers who choose reusable packaging'
    )

    boxo_instruction_email_days = fields.Integer(
        string='Send Email After (Days)',
        default=1,
        help='Number of days after order confirmation to send instruction email'
    )

    @api.onchange('boxo_deposit_amount')
    def _onchange_boxo_deposit_amount(self):
        """Update deposit product price when amount changes"""
        if self.boxo_deposit_product_id and self.boxo_deposit_amount:
            self.boxo_deposit_product_id.list_price = self.boxo_deposit_amount

    @api.onchange('boxo_disposable_surcharge_amount')
    def _onchange_boxo_disposable_surcharge_amount(self):
        """Update disposable product price when amount changes"""
        if self.boxo_disposable_product_id and self.boxo_disposable_surcharge_amount:
            self.boxo_disposable_product_id.list_price = self.boxo_disposable_surcharge_amount
