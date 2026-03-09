# -*- coding: utf-8 -*-

import json
from unittest.mock import patch, MagicMock
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestBoxoCheckout(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Get Netherlands country
        cls.country_nl = cls.env.ref('base.nl')
        cls.country_be = cls.env.ref('base.be')

        # Create test partner with NL address
        cls.partner_nl = cls.env['res.partner'].create({
            'name': 'Test Customer NL',
            'street': 'Test Street 123',
            'zip': '1234AB',
            'city': 'Amsterdam',
            'country_id': cls.country_nl.id,
            'email': 'test@example.com',
        })

        # Create test partner with BE address
        cls.partner_be = cls.env['res.partner'].create({
            'name': 'Test Customer BE',
            'street': 'Test Street 456',
            'zip': '1000',
            'city': 'Brussels',
            'country_id': cls.country_be.id,
            'email': 'test@example.be',
        })

        # Create test products
        cls.product_1 = cls.env['product.product'].create({
            'name': 'Test Product 1',
            'type': 'consu',
            'list_price': 100.0,
        })

        cls.product_2 = cls.env['product.product'].create({
            'name': 'Test Product 2',
            'type': 'consu',
            'list_price': 50.0,
        })

        # Get BOXO products from data file
        cls.deposit_product = cls.env.ref('boxo_return.product_product_boxo_deposit', raise_if_not_found=False)
        if not cls.deposit_product:
            # Fallback: create if not found
            cls.deposit_product = cls.env['product.product'].create({
                'name': 'BOXO Deposit',
                'type': 'service',
                'list_price': 3.95,
                'taxes_id': [(5, 0, 0)],
            })

        cls.disposable_product = cls.env.ref('boxo_return.product_product_boxo_disposable', raise_if_not_found=False)
        if not cls.disposable_product:
            # Fallback: create if not found
            cls.disposable_product = cls.env['product.product'].create({
                'name': 'BOXO Disposable',
                'type': 'service',
                'list_price': 0.25,
            })

        # Create or get test website
        cls.website = cls.env['website'].search([], limit=1)
        if not cls.website:
            cls.website = cls.env['website'].create({'name': 'Test Website'})

        # Get or create instruction email template
        cls.email_template = cls.env.ref('boxo_return.email_template_boxo_reusable_instructions', raise_if_not_found=False)
        if not cls.email_template:
            cls.email_template = cls.env['mail.template'].create({
                'name': 'Test BOXO Instructions',
                'model_id': cls.env.ref('sale.model_sale_order').id,
                'subject': 'Test',
                'body_html': '<p>Test</p>',
            })

        # Configure BOXO on website
        cls.website.write({
            'boxo_enabled': True,
            'boxo_deposit_amount': 3.95,
            'boxo_deposit_product_id': cls.deposit_product.id,
            'boxo_disposable_surcharge_enabled': True,
            'boxo_disposable_surcharge_amount': 0.25,
            'boxo_disposable_product_id': cls.disposable_product.id,
            'boxo_max_products': 10,
            'boxo_product_allow_mode': 'all',
            'boxo_default_packaging': 'none',
            'boxo_instruction_email_template_id': cls.email_template.id,
            'boxo_instruction_email_days': 1,
        })

    def _create_sale_order(self, partner, products_qty):
        """Helper to create a sale order"""
        order = self.env['sale.order'].create({
            'partner_id': partner.id,
            'partner_shipping_id': partner.id,
            'website_id': self.website.id,
        })

        for product, qty in products_qty:
            self.env['sale.order.line'].create({
                'order_id': order.id,
                'product_id': product.id,
                'product_uom_qty': qty,
                'price_unit': product.list_price,
            })

        return order

    def test_eligibility_country_check(self):
        """Test that BOXO is only available for NL addresses"""
        # Create order with NL address
        order_nl = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        eligible, reason = order_nl._check_boxo_eligibility()
        self.assertTrue(eligible, "BOXO should be available for NL addresses")

        # Create order with BE address
        order_be = self._create_sale_order(self.partner_be, [(self.product_1, 1)])
        eligible, reason = order_be._check_boxo_eligibility()
        self.assertFalse(eligible, "BOXO should not be available for non-NL addresses")
        self.assertIn('Netherlands', reason)

    def test_max_products_check(self):
        """Test max products eligibility rule"""
        # Set max to 5
        self.website.boxo_max_products = 5

        # Create order with 3 products (within limit)
        order_ok = self._create_sale_order(self.partner_nl, [(self.product_1, 3)])
        eligible, reason = order_ok._check_boxo_eligibility()
        self.assertTrue(eligible, "Order with 3 products should be eligible")

        # Create order with 6 products (exceeds limit)
        order_too_many = self._create_sale_order(self.partner_nl, [(self.product_1, 6)])
        eligible, reason = order_too_many._check_boxo_eligibility()
        self.assertFalse(eligible, "Order with 6 products should not be eligible")
        self.assertIn('maximum', reason.lower())

    def test_product_eligibility_all_mode(self):
        """Test product eligibility in 'all' mode"""
        self.website.boxo_product_allow_mode = 'all'

        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1), (self.product_2, 1)])
        eligible, reason = order._check_product_eligibility()
        self.assertTrue(eligible, "All products should be allowed in 'all' mode")

    def test_product_eligibility_exclude_mode(self):
        """Test product eligibility in 'exclude' mode"""
        self.website.boxo_product_allow_mode = 'exclude'
        self.website.boxo_excluded_product_ids = [(6, 0, [self.product_2.id])]

        # Order with only product_1 (not excluded)
        order_ok = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        eligible, reason = order_ok._check_product_eligibility()
        self.assertTrue(eligible, "Order without excluded products should be eligible")

        # Order with product_2 (excluded)
        order_excluded = self._create_sale_order(self.partner_nl, [(self.product_2, 1)])
        eligible, reason = order_excluded._check_product_eligibility()
        self.assertFalse(eligible, "Order with excluded product should not be eligible")

    def test_product_eligibility_include_mode(self):
        """Test product eligibility in 'include' mode"""
        self.website.boxo_product_allow_mode = 'include'
        self.website.boxo_included_product_ids = [(6, 0, [self.product_1.id])]

        # Order with only product_1 (included)
        order_ok = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        eligible, reason = order_ok._check_product_eligibility()
        self.assertTrue(eligible, "Order with only included products should be eligible")

        # Order with product_2 (not included)
        order_not_included = self._create_sale_order(self.partner_nl, [(self.product_2, 1)])
        eligible, reason = order_not_included._check_product_eligibility()
        self.assertFalse(eligible, "Order with non-included product should not be eligible")

    def test_set_reusable_packaging(self):
        """Test setting reusable packaging adds deposit line"""
        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])

        # Initially should have 1 line
        self.assertEqual(len(order.order_line), 1)

        # Set reusable packaging
        order.set_boxo_line('reusable')

        # Should now have 2 lines (product + deposit)
        self.assertEqual(len(order.order_line), 2)
        self.assertEqual(order.boxo_packaging_type, 'reusable')

        # Check deposit line exists and has is_boxo flag
        deposit_line = order.order_line.filtered(lambda l: l.product_id == self.deposit_product)
        self.assertEqual(len(deposit_line), 1)
        self.assertEqual(deposit_line.price_unit, 3.95)
        self.assertTrue(deposit_line.is_boxo, "Deposit line should have is_boxo=True")

    def test_set_disposable_packaging(self):
        """Test setting disposable packaging adds surcharge line"""
        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])

        # Set disposable packaging
        order.set_boxo_line('disposable')

        # Should have 2 lines (product + surcharge)
        self.assertEqual(len(order.order_line), 2)
        self.assertEqual(order.boxo_packaging_type, 'disposable')

        # Check surcharge line exists and has is_boxo flag
        surcharge_line = order.order_line.filtered(lambda l: l.product_id == self.disposable_product)
        self.assertEqual(len(surcharge_line), 1)
        self.assertEqual(surcharge_line.price_unit, 0.25)
        self.assertTrue(surcharge_line.is_boxo, "Surcharge line should have is_boxo=True")

    def test_remove_boxo_packaging(self):
        """Test removing BOXO packaging removes deposit/surcharge lines"""
        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])

        # Set reusable packaging
        order.set_boxo_line('reusable')
        self.assertEqual(len(order.order_line), 2)

        # Remove packaging
        order.set_boxo_line(False)

        # Should be back to 1 line
        self.assertEqual(len(order.order_line), 1)
        self.assertFalse(order.boxo_packaging_type)

    def test_switch_packaging_type(self):
        """Test switching from reusable to disposable"""
        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])

        # Set reusable
        order.set_boxo_line('reusable')
        self.assertEqual(order.boxo_packaging_type, 'reusable')
        self.assertEqual(len(order.order_line), 2)

        # Switch to disposable
        order.set_boxo_line('disposable')
        self.assertEqual(order.boxo_packaging_type, 'disposable')
        self.assertEqual(len(order.order_line), 2)

        # Should have surcharge line, not deposit
        deposit_line = order.order_line.filtered(lambda l: l.product_id == self.deposit_product)
        surcharge_line = order.order_line.filtered(lambda l: l.product_id == self.disposable_product)
        self.assertEqual(len(deposit_line), 0, "Should not have deposit line")
        self.assertEqual(len(surcharge_line), 1, "Should have surcharge line")
        self.assertTrue(surcharge_line.is_boxo, "Surcharge line should have is_boxo=True")

    def test_stock_picking_inherits_packaging(self):
        """Test that stock picking inherits packaging type from sale order"""
        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        order.set_boxo_line('reusable')
        order.action_confirm()

        # Get the picking
        picking = order.picking_ids[0]
        self.assertEqual(picking.boxo_packaging_type, 'reusable')

    def test_instruction_email_scheduling(self):
        """Test that instruction email is scheduled on order confirmation"""
        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        order.set_boxo_line('reusable')

        # Email should not be scheduled yet
        self.assertFalse(order.boxo_instruction_email_scheduled)

        # Confirm order
        order.action_confirm()

        # Email should now be scheduled
        self.assertTrue(order.boxo_instruction_email_scheduled)
        self.assertFalse(order.boxo_instruction_email_sent)

    @patch('requests.post')
    def test_postcode_api_call(self, mock_post):
        """Test BOXO API postcode check"""
        # Mock API response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'available': True, 'message': 'Service available'}
        mock_response.headers = {'content-type': 'application/json'}
        mock_post.return_value = mock_response

        # Set API key
        self.website.boxo_api_key = 'test_key_123'

        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        result = order.check_boxo_postcode_availability('1234AB', 'NL')

        # Verify API was called
        mock_post.assert_called_once()
        self.assertTrue(result['available'])

    def test_disposable_surcharge_disabled(self):
        """Test that no surcharge is added when disabled"""
        self.website.boxo_disposable_surcharge_enabled = False

        order = self._create_sale_order(self.partner_nl, [(self.product_1, 1)])
        order.set_boxo_line('disposable')

        # Should only have product line, no surcharge
        self.assertEqual(len(order.order_line), 1)
