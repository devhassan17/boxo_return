# -*- coding: utf-8 -*-

from odoo import models, fields


class DeliveryCarrier(models.Model):
    _inherit = 'delivery.carrier'

    boxo_enabled = fields.Boolean(
        string='Enable Reusable Packaging',
        default=True,
        help='Allow customers to choose reusable packaging with this delivery method. '
             'Disable this for carriers that do not support reusable packaging (e.g., pickup in store).'
    )

    boxo_note = fields.Text(
        string='Instructions',
        help='Optional instructions or notes for warehouse staff when using Reusable packaging with this carrier'
    )
