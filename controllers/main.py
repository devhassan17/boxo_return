# -*- coding: utf-8 -*-

import logging

from odoo import http, _
from odoo.http import request
from odoo.modules.module import get_manifest

_logger = logging.getLogger(__name__)

# Get module version from manifest using Odoo's standard function
BOXO_VERSION = get_manifest('boxo_return').get('version', '')


class BoxoController(http.Controller):

    @http.route('/shop/boxo/check_eligibility', type='json', auth='public', methods=['POST'], website=True)
    def check_boxo_eligibility(self, **kwargs):
        """
        Check if BOXO Return is eligible for current cart/order.
        Includes checking postal code availability via BOXO API.
        """
        try:
            order = request.website.sale_get_order()

            if not order:
                _logger.warning('[BOXO v%s] No active order found', BOXO_VERSION)
                return {
                    'success': False,
                    'error': _('No active order found'),
                }

            _logger.info('[BOXO v%s] Checking eligibility for order %s', BOXO_VERSION, order.name or order.id)

            # Get website
            website = request.website

            # Check if BOXO is enabled
            if not website.boxo_enabled:
                _logger.info('[BOXO v%s] Not enabled on website %s', BOXO_VERSION, website.name)
                return {
                    'success': True,
                    'eligible': False,
                    'reason': _('BOXO Return not enabled'),
                    'default_packaging': 'none',
                    'current_packaging': '',
                }

            # Get default packaging type
            default_packaging = website.boxo_default_packaging or 'none'

            # Check eligibility (includes API postal code check)
            eligible, reason = order._check_boxo_eligibility()

            if eligible:
                _logger.info('[BOXO v%s] Order %s eligible - Country: %s',
                           BOXO_VERSION, order.name or order.id, order.partner_shipping_id.country_id.code)
            else:
                _logger.info('[BOXO v%s] Order %s not eligible - %s',
                           BOXO_VERSION, order.name or order.id, reason)

            return {
                'success': True,
                'eligible': eligible,
                'reason': reason,
                'default_packaging': default_packaging,
                'current_packaging': order.boxo_packaging_type or '',
            }

        except Exception as e:
            _logger.error('[BOXO v%s] Error checking eligibility: %s', BOXO_VERSION, str(e), exc_info=True)
            return {
                'success': False,
                'error': str(e),
            }

    @http.route('/shop/boxo/set_packaging', type='json', auth='public', methods=['POST'], website=True)
    def set_packaging_type(self, packaging_type=None, **kwargs):
        """
        Set BOXO packaging type for current order.
        Validates eligibility and updates order line.
        """
        try:
            # Check if BOXO is enabled first
            if not request.website.boxo_enabled:
                _logger.warning('[BOXO v%s] Cannot set packaging - not enabled', BOXO_VERSION)
                return {
                    'success': False,
                    'error': _('BOXO Return is not enabled'),
                }

            order = request.website.sale_get_order()

            if not order:
                _logger.warning('[BOXO v%s] Cannot set packaging - no active order', BOXO_VERSION)
                return {
                    'success': False,
                    'error': _('No active order found'),
                }

            _logger.info('[BOXO v%s] Setting packaging %s for order %s', BOXO_VERSION, packaging_type, order.name or order.id)

            # Validate packaging type
            if packaging_type and packaging_type not in ['reusable', 'disposable', 'none']:
                _logger.warning('[BOXO v%s] Invalid packaging type: %s', BOXO_VERSION, packaging_type)
                return {
                    'success': False,
                    'error': _('Invalid packaging type'),
                }

            # Check if reusable is allowed
            if packaging_type == 'reusable':
                eligible, reason = order._check_boxo_eligibility()
                if not eligible:
                    _logger.warning('[BOXO v%s] Order %s not eligible for reusable: %s',
                                  BOXO_VERSION, order.name or order.id, reason)
                    return {
                        'success': False,
                        'error': reason,
                    }

            # Set packaging line (convert 'none' to False)
            packaging_value = False if packaging_type == 'none' else packaging_type
            order.set_boxo_line(packaging_value)

            # Return updated order summary (like delivery method does)
            return self._order_summary_values(order, packaging_type=packaging_type)

        except Exception as e:
            _logger.error('[BOXO v%s] Error setting packaging: %s', BOXO_VERSION, str(e), exc_info=True)
            return {
                'success': False,
                'error': str(e),
            }

    @http.route('/shop/boxo/get_config', type='json', auth='public', methods=['POST'], website=True)
    def get_boxo_config(self, **kwargs):
        """
        Get BOXO configuration for frontend.
        Returns formatted amounts and tooltip text.
        """
        try:
            # Get website
            website = request.website

            # Check if BOXO is enabled
            if not website.boxo_enabled:
                return {
                    'success': True,
                    'enabled': False,
                }

            # Get tooltip text (translatable field)
            tooltip_text = website.boxo_info_tooltip or ''
            info_url = website.boxo_info_url or ''

            # Get amounts and format as HTML (like delivery module)
            Monetary = request.env['ir.qweb.field.monetary']
            currency = request.website.currency_id

            deposit_amount = website.boxo_deposit_amount or 0
            disposable_surcharge_enabled = website.boxo_disposable_surcharge_enabled
            disposable_surcharge_amount = website.boxo_disposable_surcharge_amount or 0

            # Format amounts as HTML
            deposit_amount_html = Monetary.value_to_html(
                deposit_amount, {'display_currency': currency}
            )
            disposable_amount_html = Monetary.value_to_html(
                disposable_surcharge_amount, {'display_currency': currency}
            ) if disposable_surcharge_enabled and disposable_surcharge_amount > 0 else ''

            # Get default packaging
            default_packaging = website.boxo_default_packaging or 'none'

            return {
                'success': True,
                'enabled': True,
                'config': {
                    'version': BOXO_VERSION,
                    'tooltip_text': tooltip_text,
                    'info_url': info_url,
                    'deposit_amount_html': deposit_amount_html,
                    'disposable_surcharge_enabled': disposable_surcharge_enabled and disposable_surcharge_amount > 0,
                    'disposable_amount_html': disposable_amount_html,
                    'default_packaging': default_packaging,
                    # Translatable labels
                    'label_title': _('Choose a packaging'),
                    'label_reusable': _('Reusable (deposit)'),
                    'label_disposable': _('Disposable'),
                    'label_loading': _('Loading...'),
                    'label_checking': _('Checking availability...'),
                }
            }

        except Exception as e:
            _logger.error('[BOXO v%s] Error getting config: %s', BOXO_VERSION, str(e), exc_info=True)
            return {
                'success': False,
                'error': str(e),
            }

    def _order_summary_values(self, order, **kwargs):
        """
        Return order summary with formatted amounts.
        Used after setting packaging to update cart display.
        """
        Monetary = request.env['ir.qweb.field.monetary']
        currency = order.currency_id

        return {
            'success': True,
            'packaging_type': kwargs.get('packaging_type', order.boxo_packaging_type or ''),
            'amount_untaxed': Monetary.value_to_html(
                order.amount_untaxed, {'display_currency': currency}
            ),
            'amount_tax': Monetary.value_to_html(
                order.amount_tax, {'display_currency': currency}
            ),
            'amount_total': Monetary.value_to_html(
                order.amount_total, {'display_currency': currency}
            ),
        }
