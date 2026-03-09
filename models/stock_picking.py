# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    boxo_packaging_type = fields.Selection(
        [
            ('reusable', 'Reusable Packaging'),
            ('disposable', 'Disposable Packaging'),
        ],
        string='BOXO Packaging Type',
        compute='_compute_boxo_packaging',
        store=True,
        help='Type of packaging for this shipment (from sale order)'
    )

    boxo_packaging_display = fields.Char(
        string='BOXO Packaging',
        compute='_compute_boxo_packaging_display',
        help='Display value for BOXO packaging type'
    )

    @api.depends('sale_id', 'sale_id.boxo_packaging_type')
    def _compute_boxo_packaging(self):
        """Get BOXO packaging type from related sale order"""
        for picking in self:
            if picking.sale_id and picking.sale_id.boxo_packaging_type:
                picking.boxo_packaging_type = picking.sale_id.boxo_packaging_type
            else:
                picking.boxo_packaging_type = False

    @api.depends('boxo_packaging_type')
    def _compute_boxo_packaging_display(self):
        """Compute display value for packaging type"""
        for picking in self:
            if picking.boxo_packaging_type == 'reusable':
                picking.boxo_packaging_display = _('BOXO Reusable')
            elif picking.boxo_packaging_type == 'disposable':
                picking.boxo_packaging_display = _('BOXO Disposable')
            else:
                picking.boxo_packaging_display = ''
