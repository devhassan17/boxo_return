# BOXO Return - eCommerce Packaging Module

A production-ready Odoo 18 module that integrates BOXO Return functionality into Odoo eCommerce, allowing customers to choose between reusable and disposable packaging options during checkout.

## Features

### 🌍 Checkout Integration
- **Postcode Validation**: Server-side BOXO API integration for address validation
- **Country Check**: Automatic eligibility based on shipping country (Netherlands only)
- **Real-time Availability**: Dynamic packaging options based on order contents
- **Secure API Handling**: API key stored securely, never exposed to browser

### 📦 Packaging Options
- **Reusable Packaging**: Eco-friendly option with configurable deposit (no VAT)
- **Disposable Packaging**: Standard option with optional surcharge (with VAT)
- **Smart Defaults**: Pre-selected packaging type based on admin configuration
- **Dynamic Pricing**: Automatic calculation of deposits and surcharges

### ⚙️ Flexible Configuration
- **API Settings**: Easy BOXO API key configuration
- **Product Eligibility**: Three modes for controlling which products can use reusable packaging:
  - All products allowed
  - All except selected products (exclude mode)
  - Only selected products (include mode)
- **Quantity Limits**: Maximum number of items allowed in reusable packaging
- **Custom UI Text**: Fully customizable checkout widget labels and descriptions

### 📧 Automated Communication
- **Instruction Emails**: Automatic emails to customers who choose reusable packaging
- **Scheduled Delivery**: Configurable delay (e.g., 1 day after order confirmation)
- **Personalized Content**: Customer name automatically included in emails
- **Template Customization**: Full control over email content and styling

### 📊 Order Management
- **Backend Views**: Clear BOXO packaging information in order forms
- **List Filters**: Filter and search orders by packaging type
- **Portal Display**: Customers see their packaging choice in order portal
- **Stock Integration**: Packaging type visible in picking forms and delivery slips

### 🔍 Logging
- **Server-Side Logging**: All BOXO API requests and responses logged via Python logger
- **Eligibility Tracking**: Detailed logging of eligibility checks and failures
- **Console Logging**: Frontend events logged via browser console for debugging

## Installation

### 1. Prerequisites

- Odoo 18.0
- `website_sale` module installed
- `website_sale_delivery` module installed
- `stock` module installed
- `sale_management` module installed

### 2. Install the Module

1. Copy the `boxo_return` folder to your Odoo addons directory
2. Update the apps list: `Settings → Apps → Update Apps List`
3. Search for "BOXO Return"
4. Click "Install"

### 3. Initial Configuration

After installation, go to `Website → Configuration → Settings` and scroll to the **BOXO Return Configuration** section.

## Configuration Guide

### API Configuration

1. **BOXO API Key** (Required)
   - Obtain your API key from [https://docs.boxo.nu/](https://docs.boxo.nu/)
   - Enter the key in the configuration field
   - The key is stored securely and never exposed to the frontend

2. **BOXO API URL** (Optional)
   - Defaults to `https://boxo.nu`
   - Override this if BOXO provides a different endpoint for your account
   - Used for postcode eligibility checks on the server

3. **Default Packaging Type**
   - Choose between "Reusable" or "Disposable"
   - This option will be pre-selected at checkout
   - Default: Reusable

### Deposit & Pricing

4. **Reusable Packaging Deposit**
   - Set the deposit amount (default: €3.95)
   - This deposit is charged without VAT
   - A service product is created automatically

5. **Disposable Packaging Surcharge**
   - Enable/disable surcharge for disposable packaging
   - Set surcharge amount (default: €0.25)
   - This surcharge includes VAT
   - If disabled, disposable packaging has no additional cost

### Product Eligibility Rules

6. **Eligibility Mode**
   - **All products allowed**: Any product can use reusable packaging
   - **All except selected**: Exclude specific products from reusable packaging
   - **Only selected products**: Only listed products can use reusable packaging

7. **Product Lists**
   - For "exclude" mode: Select products that cannot use reusable packaging
   - For "include" mode: Select products that can use reusable packaging
   - Lists are preserved when switching between modes

8. **Maximum Products**
   - Set maximum total quantity allowed in reusable packaging
   - Default: 10 items
   - Orders exceeding this limit will only see disposable option

### Email Configuration

9. **Instruction Email Template**
   - Default template is created automatically
   - Customize template in `Settings → Technical → Email Templates`
   - Template ID: "BOXO Return: Reusable Packaging Instructions"

10. **Send Email After**
   - Set number of days after order confirmation
   - Default: 1 day
   - Email is sent automatically by cron job

## How It Works

### Customer Experience

1. **Shopping Cart**
   - Customer adds products to cart
   - Proceeds to checkout

2. **Address Entry**
   - Customer enters shipping address
   - System checks if address is in Netherlands
   - Postal code is validated

3. **Packaging Selection** (if eligible)
   - Widget appears showing two options:
     - Reusable packaging (with deposit amount)
     - Disposable packaging (with/without surcharge)
   - Info icon provides more information
   - Default option is pre-selected
   - Customer can change selection

4. **Order Confirmation**
   - Deposit or surcharge is added to order
   - Customer receives order confirmation
   - If reusable packaging: instruction email scheduled

5. **Instruction Email** (reusable only)
   - Sent 1 day after order confirmation (configurable)
   - Contains return instructions
   - Includes customer's first name
   - Links to return point finder

### Admin Experience

1. **Order Management**
   - View packaging type in order form
   - Filter orders by packaging type
   - See deposit/surcharge amounts

2. **Fulfillment**
   - Packaging type visible in picking form
   - Shows on delivery slip/packing list
   - Warehouse staff know which packaging to use

3. **Monitoring**
   - View server logs for API calls and eligibility checks
   - Track email delivery via order records
   - Debug frontend issues via browser console

## Running Tests

The module includes comprehensive unit tests.

### Run All Tests

```bash
odoo-bin -d YOUR_DATABASE -i boxo_return --test-enable --test-tags boxo_return --stop-after-init
```

### Run Specific Tests

```bash
odoo-bin -d YOUR_DATABASE --test-enable --test-tags /boxo_return --stop-after-init
```

### Test Coverage

Tests include:
- ✅ Country eligibility checks
- ✅ Product eligibility (all three modes)
- ✅ Maximum products limit
- ✅ Deposit line creation
- ✅ Surcharge line creation
- ✅ Packaging type switching
- ✅ Stock picking inheritance
- ✅ Email scheduling
- ✅ Server-side logging
- ✅ BOXO API integration (mocked)

## Troubleshooting

### BOXO Widget Not Showing

**Possible causes:**
1. Shipping address not in Netherlands
2. Order exceeds maximum products limit
3. Order contains excluded products
4. No shipping address entered yet
5. Delivery method is in-store pickup

**Solution:** Check Odoo server logs to see why eligibility failed. All eligibility checks are logged with detailed reasons.

### API Key Not Working

**Check:**
1. API key is correctly entered (no extra spaces)
2. API key is valid and active
3. Check Odoo server logs for API error messages
4. Verify at https://docs.boxo.nu/

### Deposit/Surcharge Not Added

**Check:**
1. Deposit/surcharge products exist (created automatically on first save)
2. Packaging type is properly set on order
3. Check order lines for BOXO products

### Emails Not Sending

**Check:**
1. Email template is configured
2. Cron job is active (`Settings → Technical → Automation → Scheduled Actions`)
3. Outgoing email server is configured
4. Check order's "BOXO Instruction Email Scheduled" date

## API Reference

### BOXO API Endpoints (Documentation)

This module integrates with the BOXO API. For official API documentation, visit:
[https://docs.boxo.nu/](https://docs.boxo.nu/)

### Module Controllers

#### Check Eligibility
```javascript
POST /shop/boxo/check_eligibility

Response:
{
  "success": true,
  "eligible": true,
  "reason": "BOXO Return available",
  "default_packaging": "reusable",
  "current_packaging": "reusable"
}
```

#### Check Postcode
```javascript
POST /shop/boxo/check_postcode
Body: {
  "postcode": "1234AB",
  "country_code": "NL"
}

Response:
{
  "success": true,
  "available": true,
  "reason": "Service available"
}
```

#### Set Packaging
```javascript
POST /shop/boxo/set_packaging
Body: {
  "packaging_type": "reusable"  // or "disposable" or null
}

Response:
{
  "success": true,
  "packaging_type": "reusable",
  "deposit_amount": 3.95,
  "disposable_fee": 0.0,
  "order_total": 103.95
}
```

#### Get Configuration
```javascript
POST /shop/boxo/get_config

Response:
  {
    "success": true,
    "config": {
      "checkout_title": "Choose a packaging",
      "deposit_amount": 3.95,
      ...
    }
  }
```

## Module Structure

```
boxo_return/
├── __init__.py
├── __manifest__.py
├── models/
│   ├── __init__.py
│   ├── res_config_settings.py    # Configuration model
│   ├── sale_order.py              # Sale order extension
│   └── stock_picking.py           # Stock picking extension
├── controllers/
│   ├── __init__.py
│   └── main.py                    # AJAX endpoints
├── views/
│   ├── res_config_settings_views.xml
│   ├── sale_order_views.xml
│   ├── stock_picking_views.xml
│   └── website_sale_templates.xml
├── security/
│   └── ir.model.access.csv
├── data/
│   ├── boxo_data.xml              # Default configuration
│   ├── mail_template_data.xml     # Email template
│   └── cron_data.xml              # Scheduled actions
├── static/
│   └── src/
│       ├── js/
│       │   └── boxo_checkout.js   # Frontend JavaScript
│       └── scss/
│           └── boxo_checkout.scss # Styling
├── i18n/
│   └── nl.po                      # Dutch translations
├── tests/
│   ├── __init__.py
│   └── test_boxo_checkout.py      # Unit tests
└── README.md
```

## Support & Contribution

### Reporting Issues

If you encounter any issues, please:
1. Check Odoo server logs for detailed information
2. Review this README
3. Check browser console for frontend errors

### Contributing

Contributions are welcome! Please ensure:
- All tests pass
- Code follows Odoo coding standards
- New features include tests
- Documentation is updated

## License

LGPL-3

## Credits

- **BOXO API**: [https://www.boxo.nu/](https://www.boxo.nu/)
- **Odoo Framework**: [https://www.odoo.com/](https://www.odoo.com/)

## Changelog

### Version 1.0.0 (2024-01-01)
- Initial release
- BOXO API integration
- Reusable/disposable packaging options
- Product eligibility rules
- Automated instruction emails
- Server-side and console logging
- Dutch translations
- Comprehensive test coverage
