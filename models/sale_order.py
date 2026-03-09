# -*- coding: utf-8 -*-

import requests
import json
import logging
from datetime import datetime, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.modules.module import get_manifest

_logger = logging.getLogger(__name__)

# Get module version from manifest using Odoo's standard function
BOXO_VERSION = get_manifest('boxo_return').get('version', '')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # BOXO Packaging Fields
    boxo_packaging_type = fields.Selection(
        [
            ('reusable', 'Reusable Packaging'),
            ('disposable', 'Disposable Packaging'),
        ],
        string='BOXO Packaging Type',
        copy=False,
        tracking=True,
        help='Type of packaging chosen by customer'
    )

    boxo_instruction_email_sent = fields.Boolean(
        string='BOXO Instruction Email Sent',
        default=False,
        copy=False,
        help='Whether instruction email has been sent'
    )

    boxo_instruction_email_scheduled = fields.Datetime(
        string='Email Scheduled For',
        copy=False,
        help='When the instruction email is scheduled to be sent'
    )

    def _check_boxo_eligibility(self):
        """
        Check if BOXO Return is eligible for this order

        Returns:
            tuple: (is_eligible: bool, reason: str)
        """
        self.ensure_one()

        # Get website
        website = self.website_id or self.env['website'].get_current_website()

        # Check if BOXO is enabled on this website
        if not website.boxo_enabled:
            _logger.info('BOXO eligibility check failed for order %s: BOXO not enabled on website', self.name or self.id)
            return False, _('BOXO Return not enabled')

        # Check if shipping address exists
        if not self.partner_shipping_id:
            _logger.info('BOXO eligibility check failed for order %s: No shipping address', self.name or self.id)
            return False, _('No shipping address')

        # Check for in-store pickup
        if self._is_pickup_order():
            _logger.info('BOXO eligibility check failed for order %s: In-store pickup', self.name or self.id)
            return False, _('In-store pickup - no packaging needed')

        # Check if delivery carrier supports BOXO (only if delivery module is installed)
        if self.carrier_id and hasattr(self.carrier_id, 'boxo_enabled') and not self.carrier_id.boxo_enabled:
            _logger.info('BOXO eligibility check failed for order %s: Carrier %s does not support BOXO', 
                        self.name or self.id, self.carrier_id.name)
            return False, _('Reusable packaging is not available for %s') % self.carrier_id.name

        # Check country
        if not self.partner_shipping_id.country_id:
            _logger.info('BOXO eligibility check failed for order %s: No country specified', self.name or self.id)
            return False, _('No country specified')

        # Check if allowed countries are configured
        if not website.boxo_country_ids:
            _logger.info('BOXO eligibility check failed for order %s: No countries configured', self.name or self.id)
            return False, _('BOXO Return countries not configured')

        # Check if country is in allowed countries list
        if self.partner_shipping_id.country_id not in website.boxo_country_ids:
            _logger.info(
                'BOXO eligibility check failed for order %s: Country %s not in allowed countries',
                self.name or self.id,
                self.partner_shipping_id.country_id.code
            )
            return False, _('BOXO Return is not available in %s') % self.partner_shipping_id.country_id.name

        # Check postal code exists
        if not self.partner_shipping_id.zip:
            _logger.info('BOXO eligibility check failed for order %s: No postal code', self.name or self.id)
            return False, _('No postal code specified')

        # Check product eligibility
        eligible, reason = self._check_product_eligibility()
        if not eligible:
            _logger.info(
                'BOXO eligibility check failed for order %s: Product restriction - %s',
                self.name or self.id,
                reason
            )
            return False, reason

        # Check max products
        total_qty = sum(line.product_uom_qty for line in self.order_line if line.product_id.type != 'service')
        max_products = website.boxo_max_products or 10

        if total_qty > max_products:
            _logger.info(
                'BOXO eligibility check failed for order %s: Exceeds max products (%d > %d)',
                self.name or self.id,
                total_qty,
                max_products
            )
            return False, _('Order contains %d items, maximum is %d') % (total_qty, max_products)

        # Check postal code availability via BOXO API
        if self.partner_shipping_id.zip and self.partner_shipping_id.country_id:
            _logger.info(
                '[BOXO v%s] Checking API availability for order %s - Country: %s',
                BOXO_VERSION,
                self.name or self.id,
                self.partner_shipping_id.country_id.code
            )
            api_result = self.check_boxo_postcode_availability(
                self.partner_shipping_id.zip,
                self.partner_shipping_id.country_id.code
            )

            if not api_result.get('available'):
                _logger.info(
                    '[BOXO v%s] Order %s API check failed: %s',
                    BOXO_VERSION,
                    self.name or self.id,
                    api_result.get('reason', 'Unknown reason')
                )
                return False, api_result.get('reason', _('Service not available'))

        _logger.info('[BOXO v%s] Order %s passed eligibility check', BOXO_VERSION, self.name or self.id)
        return True, _('BOXO Return available')

    def _is_pickup_order(self):
        """Check if this is an in-store pickup order"""
        self.ensure_one()

        if not self.carrier_id:
            return False

        # Check if carrier is marked as pickup
        # This depends on how your delivery methods are configured
        # You might need to add a field to delivery.carrier or use naming convention
        if hasattr(self.carrier_id, 'is_pickup') and self.carrier_id.is_pickup:
            return True

        # Alternative: check by name (adjust as needed)
        pickup_keywords = ['pickup', 'afhalen', 'collect']
        carrier_name = self.carrier_id.name.lower()
        return any(keyword in carrier_name for keyword in pickup_keywords)

    def _check_product_eligibility(self):
        """
        Check if all products in order are eligible for reusable packaging

        Returns:
            tuple: (is_eligible: bool, reason: str)
        """
        self.ensure_one()

        # Get website
        website = self.website_id or self.env['website'].get_current_website()
        allow_mode = website.boxo_product_allow_mode or 'all'

        # Mode 1: All products allowed
        if allow_mode == 'all':
            return True, _('All products allowed')

        # Get product IDs from order lines (excluding service products and BOXO products)
        order_products = self.order_line.filtered(
            lambda l: l.product_id.type != 'service' and not self._is_boxo_product(l.product_id)
        ).mapped('product_id')

        if not order_products:
            return True, _('No physical products in order')

        # Mode 2: All except selected products
        if allow_mode == 'exclude':
            excluded_products = website.boxo_excluded_product_ids

            restricted_products = order_products.filtered(lambda p: p in excluded_products)
            if restricted_products:
                product_names = ', '.join(restricted_products.mapped('name'))
                return False, _('Order contains excluded products: %s') % product_names

            return True, _('No excluded products in order')

        # Mode 3: Only selected products allowed
        if allow_mode == 'include':
            included_products = website.boxo_included_product_ids

            restricted_products = order_products.filtered(lambda p: p not in included_products)
            if restricted_products:
                product_names = ', '.join(restricted_products.mapped('name'))
                return False, _('Order contains products not allowed for reusable packaging: %s') % product_names

            return True, _('All products are in allowed list')

        return True, _('Unknown allow mode')

    def _is_boxo_product(self, product):
        """Check if product is a BOXO-related product (deposit/surcharge)"""
        # Get website
        website = self.website_id or self.env['website'].get_current_website()

        boxo_products = [website.boxo_deposit_product_id, website.boxo_disposable_product_id]
        return product in boxo_products

    def set_boxo_line(self, packaging_type):
        """
        Set BOXO packaging type and add corresponding line
        Following the pattern of delivery module's set_delivery_line()

        :param packaging_type: 'reusable', 'disposable', or False to remove
        """
        self._remove_boxo_line()
        for order in self:
            if not packaging_type:
                _logger.info('BOXO packaging removed from order %s', order.name or order.id)
                order.boxo_packaging_type = False
                continue

            _logger.info('BOXO packaging set to %s for order %s', packaging_type, order.name or order.id)
            order.boxo_packaging_type = packaging_type
            order._create_boxo_line(packaging_type)
        return True

    def _remove_boxo_line(self):
        """
        Remove BOXO packaging lines from the sales orders
        Following the pattern of delivery module's _remove_delivery_line()
        """
        boxo_lines = self.order_line.filtered("is_boxo")
        if not boxo_lines:
            return

        # Check if any line has been invoiced
        to_delete = boxo_lines.filtered(lambda x: x.qty_invoiced == 0)
        if not to_delete:
            raise UserError(
                _('You cannot update the BOXO packaging on an order where it was already invoiced!\n\n'
                  'The following BOXO lines have already been processed:\n\n')
                + '\n'.join(['- %s: %s x %s' % (
                    line.product_id.with_context(display_default_code=False).display_name,
                    line.qty_invoiced,
                    line.price_unit
                ) for line in boxo_lines])
            )
        to_delete.unlink()

    def _prepare_boxo_line_vals(self, packaging_type):
        """
        Prepare values for BOXO line creation
        Following the pattern of delivery module's _prepare_delivery_line_vals()

        :param packaging_type: 'reusable' or 'disposable'
        :return: dict of values for sale.order.line
        """
        self.ensure_one()

        # Get website
        website = self.website_id or self.env['website'].get_current_website()

        # Set language context
        context = {}
        if self.partner_id:
            context['lang'] = self.partner_id.lang

        if packaging_type == 'reusable':
            product = website.boxo_deposit_product_id
            price_unit = website.boxo_deposit_amount or 3.95
            # No taxes on deposit
            taxes_ids = []
        elif packaging_type == 'disposable':
            if not website.boxo_disposable_surcharge_enabled:
                return None
            product = website.boxo_disposable_product_id
            price_unit = website.boxo_disposable_surcharge_amount or 0.25
            # Apply fiscal position for disposable surcharge
            taxes = product.taxes_id._filter_taxes_by_company(self.company_id)
            if self.partner_id and self.fiscal_position_id:
                taxes_ids = self.fiscal_position_id.map_tax(taxes).ids
            else:
                taxes_ids = taxes.ids
        else:
            return None

        if not product or not product.exists():
            _logger.warning('BOXO product for %s packaging not found', packaging_type)
            return None

        # Prepare product name
        product_name = product.with_context(lang=self.partner_id.lang).display_name if self.partner_id else product.name

        # Prepare values
        values = {
            'order_id': self.id,
            'name': product_name,
            'price_unit': price_unit,
            'product_uom_qty': 1,
            'product_uom': product.uom_id.id,
            'product_id': product.id,
            'tax_id': [(6, 0, taxes_ids)],
            'is_boxo': True,
        }

        # Set sequence to be last
        if self.order_line:
            values['sequence'] = self.order_line[-1].sequence + 1

        del context
        return values

    def _create_boxo_line(self, packaging_type):
        """
        Create BOXO packaging line
        Following the pattern of delivery module's _create_delivery_line()

        :param packaging_type: 'reusable' or 'disposable'
        :return: created sale.order.line record
        """
        self.ensure_one()

        values = self._prepare_boxo_line_vals(packaging_type)
        if not values:
            return None

        boxo_line = self.env['sale.order.line'].sudo().create(values)
        return boxo_line

    def action_confirm(self):
        """Override to schedule instruction email for reusable packaging"""
        res = super(SaleOrder, self).action_confirm()

        for order in self:
            if order.boxo_packaging_type == 'reusable' and not order.boxo_instruction_email_sent:
                order._schedule_boxo_instruction_email()

        return res

    def _schedule_boxo_instruction_email(self):
        """Schedule instruction email to be sent after configured number of days"""
        self.ensure_one()

        # Get website
        website = self.website_id or self.env['website'].get_current_website()

        days_after = website.boxo_instruction_email_days or 1
        template = website.boxo_instruction_email_template_id

        if not template:
            _logger.warning('BOXO instruction email template not configured')
            return

        if not template.exists():
            _logger.warning('BOXO instruction email template (ID: %s) not found', template.id)
            return

        # Schedule email
        scheduled_date = datetime.now() + timedelta(days=days_after)
        self.boxo_instruction_email_scheduled = scheduled_date

        # Note: Actual email sending will be handled by cron job
        _logger.info('BOXO instruction email scheduled for order %s on %s', self.name, scheduled_date)

    @api.model
    def _cron_send_boxo_instruction_emails(self):
        """Cron job to send scheduled BOXO instruction emails"""
        now = datetime.now()

        orders = self.search([
            ('boxo_packaging_type', '=', 'reusable'),
            ('boxo_instruction_email_sent', '=', False),
            ('boxo_instruction_email_scheduled', '!=', False),
            ('boxo_instruction_email_scheduled', '<=', now),
            ('state', 'in', ['sale', 'done']),
        ])

        for order in orders:
            try:
                # Get website and template for this specific order
                website = order.website_id or self.env['website'].get_current_website()
                template = website.boxo_instruction_email_template_id

                if not template:
                    _logger.warning('BOXO instruction email template not configured for website %s', website.name)
                    continue

                if not template.exists():
                    _logger.warning('BOXO instruction email template (ID: %s) not found', template.id)
                    continue

                template.send_mail(order.id, force_send=True)
                order.boxo_instruction_email_sent = True
                _logger.info('Sent BOXO instruction email for order %s', order.name)
            except Exception as e:
                _logger.error('Failed to send BOXO instruction email for order %s: %s', order.name, str(e))

    def check_boxo_postcode_availability(self, postcode, country_code):
        """
        Check BOXO availability via API for given postcode
        API Endpoint: GET /service-available/{postalCode}
        Documentation: https://docs.boxo.nu/#tag/Postal-Code

        :param postcode: Postal code to check (Dutch format: 1234AB)
        :param country_code: Country code (ISO 2-letter, currently only NL supported)
        :return: dict with 'available' (bool) and 'reason' (str)
        """
        self.ensure_one()

        # Get website configuration
        website = self.website_id or self.env['website'].get_current_website()
        
        # Test mode bypass - skip API validation
        if website.boxo_test_mode:
            _logger.info(
                '[BOXO v%s] Test mode enabled for order %s - Skipping API postcode validation',
                BOXO_VERSION,
                self.name or self.id
            )
            return {
                'available': True,
                'reason': _('Service available') + ' (Test Mode)'
            }
        
        api_url = website.boxo_api_url or 'https://api.boxo.nu'
        api_key = website.boxo_api_key

        # Validate API key
        if not api_key:
            _logger.warning('BOXO API key not configured for website %s', website.name)
            return {
                'available': False,
                'reason': 'API key not configured'
            }

        # Clean up postcode (remove spaces, convert to uppercase for Dutch postcodes)
        # API expects format: 1234AB (no spaces)
        clean_postcode = postcode.replace(' ', '').upper() if postcode else ''

        if not clean_postcode:
            return {
                'available': False,
                'reason': 'No postal code provided'
            }

        # Build API endpoint URL
        endpoint_url = f'{api_url}/service-available/{clean_postcode}'

        # Prepare headers with API key
        headers = {
            'X-Api-Key': api_key,
            'Accept': 'application/json'
        }

        try:
            response = requests.get(endpoint_url, headers=headers, timeout=10)

            # Parse response according to API specification
            if response.status_code == 200:
                # Success - parse JSON response
                try:
                    response_data = response.json()
                    # API returns: {"available": boolean}
                    available = response_data.get('available', False)
                    reason = _('Service available') if available else _('Service not available in this postal code')

                    _logger.info(
                        '[BOXO v%s] API check for order %s - Country: %s, Available: %s',
                        BOXO_VERSION,
                        self.name or self.id,
                        country_code,
                        available
                    )

                    return {
                        'available': available,
                        'reason': reason
                    }
                except (json.JSONDecodeError, ValueError) as e:
                    _logger.error(
                        '[BOXO v%s] API invalid JSON for order %s - Country: %s',
                        BOXO_VERSION,
                        self.name or self.id,
                        country_code
                    )
                    return {
                        'available': False,
                        'reason': _('Invalid API response')
                    }

            elif response.status_code == 400:
                # Bad request - invalid postal code format
                _logger.warning(
                    '[BOXO v%s] API 400 for order %s - Country: %s (invalid format)',
                    BOXO_VERSION,
                    self.name or self.id,
                    country_code
                )
                return {
                    'available': False,
                    'reason': _('Invalid postal code format')
                }

            elif response.status_code == 401:
                # Unauthorized - invalid API key
                _logger.error(
                    '[BOXO v%s] API authentication failed for order %s',
                    BOXO_VERSION,
                    self.name or self.id
                )
                return {
                    'available': False,
                    'reason': _('API authentication failed')
                }

            elif response.status_code == 404:
                # Not found - service not available for postal code
                _logger.info(
                    '[BOXO v%s] Service not available for order %s - Country: %s',
                    BOXO_VERSION,
                    self.name or self.id,
                    country_code
                )
                return {
                    'available': False,
                    'reason': _('Service not available in this postal code')
                }

            else:
                # Other error
                _logger.error(
                    '[BOXO v%s] API error %s for order %s - Country: %s',
                    BOXO_VERSION,
                    response.status_code,
                    self.name or self.id,
                    country_code
                )
                return {
                    'available': False,
                    'reason': _('API error: %s') % response.status_code
                }

        except requests.Timeout:
            _logger.error(
                '[BOXO v%s] API timeout for order %s - Country: %s',
                BOXO_VERSION,
                self.name or self.id,
                country_code
            )
            return {
                'available': False,
                'reason': _('API request timeout')
            }

        except requests.RequestException as e:
            # Network or connection error
            _logger.error(
                '[BOXO v%s] API connection failed for order %s - Country: %s',
                BOXO_VERSION,
                self.name or self.id,
                country_code
            )
            return {
                'available': False,
                'reason': _('API connection failed')
            }
