# -*- coding: utf-8 -*-

from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    is_boxo = fields.Boolean(
        string="Is a BOXO Packaging",
        default=False,
        help="Technical field to identify BOXO deposit/surcharge lines"
    )

    def _is_not_sellable_line(self):
        """BOXO lines are not sellable"""
        return self.is_boxo or super()._is_not_sellable_line()

    def unlink(self):
        """When deleting BOXO line, clear packaging type from order"""
        boxo_lines = self.filtered('is_boxo')
        if boxo_lines:
            for order in boxo_lines.mapped('order_id'):
                order.boxo_packaging_type = False
        return super().unlink()

    def _check_line_unlink(self):
        """Allow deletion of BOXO lines from confirmed orders"""
        undeletable_lines = super()._check_line_unlink()
        return undeletable_lines.filtered(lambda line: not line.is_boxo)

    def _compute_pricelist_item_id(self):
        """Exclude BOXO lines from pricelist computation"""
        boxo_lines = self.filtered('is_boxo')
        super(SaleOrderLine, self - boxo_lines)._compute_pricelist_item_id()
        boxo_lines.pricelist_item_id = False
