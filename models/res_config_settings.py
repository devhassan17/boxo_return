# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    boxo_enabled = fields.Boolean(related='website_id.boxo_enabled', readonly=False)
    boxo_test_mode = fields.Boolean(related='website_id.boxo_test_mode', readonly=False)
    boxo_country_ids = fields.Many2many(related='website_id.boxo_country_ids', readonly=False)
    boxo_api_key = fields.Char(related='website_id.boxo_api_key', readonly=False)
    boxo_api_url = fields.Char(related='website_id.boxo_api_url', readonly=False)
    boxo_default_packaging = fields.Selection(related='website_id.boxo_default_packaging', readonly=False)
    boxo_deposit_amount = fields.Float(related='website_id.boxo_deposit_amount', readonly=False)
    boxo_deposit_product_id = fields.Many2one(related='website_id.boxo_deposit_product_id', readonly=False)
    boxo_disposable_surcharge_enabled = fields.Boolean(related='website_id.boxo_disposable_surcharge_enabled', readonly=False)
    boxo_disposable_surcharge_amount = fields.Float(related='website_id.boxo_disposable_surcharge_amount', readonly=False)
    boxo_disposable_product_id = fields.Many2one(related='website_id.boxo_disposable_product_id', readonly=False)
    boxo_product_allow_mode = fields.Selection(related='website_id.boxo_product_allow_mode', readonly=False)
    boxo_excluded_product_ids = fields.Many2many(related='website_id.boxo_excluded_product_ids', readonly=False,)
    boxo_included_product_ids = fields.Many2many(related='website_id.boxo_included_product_ids', readonly=False)
    boxo_max_products = fields.Integer(related='website_id.boxo_max_products', readonly=False)
    boxo_info_tooltip = fields.Char(related='website_id.boxo_info_tooltip', readonly=False)
    boxo_info_url = fields.Char(related='website_id.boxo_info_url', readonly=False)
    boxo_instruction_email_template_id = fields.Many2one(related='website_id.boxo_instruction_email_template_id', readonly=False)
    boxo_instruction_email_days = fields.Integer(related='website_id.boxo_instruction_email_days', readonly=False)
