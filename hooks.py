# -*- coding: utf-8 -*-


def post_init_hook(env):
    """
    Set default values for all existing websites
    This ensures fields are populated on module install
    """

    # Find Netherlands
    netherlands = env['res.country'].search([('code', '=', 'NL')], limit=1)

    # Get BOXO products
    deposit_product = env.ref('boxo_return.product_product_boxo_deposit', raise_if_not_found=False)
    disposable_product = env.ref('boxo_return.product_product_boxo_disposable', raise_if_not_found=False)

    # Get email template
    email_template = env.ref('boxo_return.email_template_boxo_reusable_instructions', raise_if_not_found=False)

    # Default tooltip texts
    tooltip_text_en = 'We send your order in reusable shipping packaging. Return the packaging at a drop-off point near you and immediately receive your deposit of €3.95 back. Click for more information.'
    tooltip_text_nl = 'We versturen je bestelling in een herbruikbare verzendverpakking. Lever de verpakking in bij een inleverpunt in je buurt en ontvang direct je statiegeld van €3,95 terug. Klik voor meer informatie.'

    # Get all websites
    websites = env['website'].search([])

    for website in websites:
        values = {}

        # Only set if boxo_country_ids is empty
        if not website.boxo_country_ids and netherlands:
            values['boxo_country_ids'] = [(6, 0, [netherlands.id])]

        # Only set if boxo_deposit_product_id is empty
        if not website.boxo_deposit_product_id and deposit_product:
            values['boxo_deposit_product_id'] = deposit_product.id

        # Only set if boxo_disposable_product_id is empty
        if not website.boxo_disposable_product_id and disposable_product:
            values['boxo_disposable_product_id'] = disposable_product.id

        # Only set if boxo_instruction_email_template_id is empty
        if not website.boxo_instruction_email_template_id and email_template:
            values['boxo_instruction_email_template_id'] = email_template.id

        # Set default tooltip text if empty
        if not website.boxo_info_tooltip:
            # Get the website's default language
            lang_code = website.default_lang_id.code if website.default_lang_id else 'en_US'
            
            # Set text based on language
            if lang_code.startswith('nl'):
                values['boxo_info_tooltip'] = tooltip_text_nl
            else:
                values['boxo_info_tooltip'] = tooltip_text_en

        if values:
            website.write(values)
