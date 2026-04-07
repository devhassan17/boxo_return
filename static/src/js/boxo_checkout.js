/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";
import { rpc } from "@web/core/network/rpc";

/**
 * BOXO Packaging Selection Widget
 * Handles the interactive packaging selection in checkout
 * Follows the same pattern as delivery method selection
 */
publicWidget.registry.BoxoCheckout = publicWidget.Widget.extend({
    selector: '#shop_checkout',
    events: {
        'click input[name="boxo_packaging"]': '_onPackagingClick',
        'click li[name="boxo_packaging_option"]': '_onPackagingOptionRowClick',
        // Address changes that affect BOXO eligibility
        'click div[name="address_card"]': '_onAddressChange',
        'change select[name="country_id"]': '_onAddressChange',
        'change input[name="zip"]': '_onAddressChange',
        'change #shipping_use_same': '_onAddressChange',
        // Delivery method changes that affect BOXO eligibility
        'change input[name="delivery_type"]': '_onDeliveryMethodChange',
        'click label.o_delivery_carrier_label': '_onDeliveryMethodChange',
    },

    /**
     * Initialize widget and check eligibility.
     */
    async start() {
        await this._super(...arguments);
        this.mainButton = document.querySelector('a[name="website_sale_main_button"]');
        await this._loadBoxoConfig();
        await this._checkEligibility();
    },

    /**
     * Load configuration from server.
     */
    async _loadBoxoConfig() {
        try {
            const result = await rpc('/shop/boxo/get_config', {});

            if (result.success && result.enabled) {
                this.boxoConfig = result.config;
                this.version = result.config.version || '1.0.0';
                console.log(`[BOXO v${this.version}] Widget initialized`);
                this._updateUITexts();
            }
        } catch (error) {
            console.error('[BOXO] Failed to load config:', error);
        }
    },

    /**
     * Update amounts from server configuration.
     * Text labels are translated via QWeb arch_db translations (nl.po).
     * Tooltip text is static in the template and translated via .po files.
     */
    _updateUITexts() {
        const config = this.boxoConfig;

        // Initialize Bootstrap 5 tooltip on the info link (text comes from template title attribute)
        const linkElement = document.getElementById('boxo_info_link');
        if (linkElement && typeof window.bootstrap !== 'undefined' && window.bootstrap.Tooltip) {
            const existingTooltip = window.bootstrap.Tooltip.getInstance(linkElement);
            if (existingTooltip) {
                existingTooltip.dispose();
            }
            new window.bootstrap.Tooltip(linkElement, {
                placement: 'top',
                trigger: 'hover focus',
            });
        }

        // Show/hide disposable amount based on config
        if (config.disposable_surcharge_enabled && config.disposable_amount_html) {
            $('#boxo_disposable_amount').html(config.disposable_amount_html);
            $('#boxo_disposable_amount').show();
        } else {
            $('#boxo_disposable_amount').hide();
        }
    },

    /**
     * Check eligibility for current cart.
     */
    async _checkEligibility() {
        const widget = $('#boxo_packaging_widget');
        const loading = $('#boxo_loading');
        const error = $('#boxo_error');
        const options = $('#boxo_packaging_options');

        // If the widget is already visible and showing options, keep it visible
        // during re-checks to prevent flicker. Only hide on initial load.
        const isRecheck = widget.is(':visible') && options.is(':visible');
        if (!isRecheck) {
            loading.hide();
            error.hide();
            options.hide();
        }

        try {
            const result = await rpc('/shop/boxo/check_eligibility', {});

            if (!result.success) {
                console.warn(`[BOXO v${this.version}] Eligibility check failed:`, result.error);
                this._showError(result.error || 'Failed to check eligibility');
                widget.hide();
                return;
            }

            if (!result.eligible) {
                console.info(`[BOXO v${this.version}] Not eligible: ${result.reason}`);
                this._showError(result.reason || 'Reusable packaging is not available for this order');
                widget.hide();

                // If there was a packaging selection before, remove it from the order
                if (result.current_packaging) {
                    console.info(`[BOXO v${this.version}] Removing packaging from order: ${result.current_packaging}`);
                    this._removePackaging();
                }
                return;
            }

            // Show BOXO widget only after eligibility confirmed
            console.info(`[BOXO v${this.version}] Order eligible`);
            options.show();
            // Smooth reveal to prevent layout shift flicker on first load
            if (widget.is(':visible')) {
                widget.show();
            } else {
                widget.slideDown(200);
            }

            // Only set default selection if no selection has been made yet
            const currentlySelected = $('input[name="boxo_packaging"]:checked').val();
            
            if (!currentlySelected) {
                // No selection yet, apply default or current from order
                let selectedValue = null;
                
                if (result.current_packaging) {
                    // Order already has a packaging type, restore it
                    selectedValue = result.current_packaging;
                } else if (result.default_packaging && result.default_packaging !== 'none') {
                    // No packaging yet, use default
                    selectedValue = result.default_packaging;
                }
                
                if (selectedValue) {
                    const $radio = $(`input[name="boxo_packaging"][value="${selectedValue}"]`);
                    if ($radio.length) {
                        $radio.prop('checked', true);
                        
                        // If this is a new default (not from order), set it on the server
                        // and refresh the cart summary to show the new line item.
                        if (!result.current_packaging && result.default_packaging) {
                            console.info(`[BOXO v${this.version}] Applying default packaging: ${selectedValue}`);
                            this._setPackaging(selectedValue);
                        }
                    }
                }
            }
            // If there's already a selection, keep it (user has chosen)

        } catch (error) {
            console.error(`[BOXO v${this.version}] Error checking eligibility:`, error);
            this._showError('Failed to check availability');
            widget.hide();
        }
    },

    /**
     * Handle address changes and re-check eligibility (debounced).
     */
    _onAddressChange() {
        // Debounce to avoid multiple calls when user is typing or quickly changing fields
        clearTimeout(this._addressChangeTimeout);
        this._addressChangeTimeout = setTimeout(() => {
            console.info(`[BOXO v${this.version}] Address changed, re-checking eligibility`);
            this._checkEligibility();
        }, 800); // Wait 800ms after last change before re-checking
    },

    /**
     * Handle delivery method changes and re-check eligibility.
     */
    _onDeliveryMethodChange(ev) {
        // Ignore clicks originating from within the BOXO packaging widget itself
        // to prevent unnecessary eligibility rechecks when the user changes packaging type.
        if (ev && ev.currentTarget && ev.currentTarget.closest('#boxo_packaging_widget')) {
            return;
        }
        // Re-check immediately when delivery method changes
        clearTimeout(this._deliveryChangeTimeout);
        this._deliveryChangeTimeout = setTimeout(() => {
            console.info(`[BOXO v${this.version}] Delivery method changed, re-checking eligibility`);
            this._checkEligibility();
        }, 300); // Short delay to ensure delivery method is set
    },

    /**
     * Handle clicks on packaging option row.
     */
    _onPackagingOptionRowClick(ev) {
        // Don't trigger radio if clicking on the input itself
        if (ev.target.closest('input[name="boxo_packaging"]')) {
            return;
        }
        // Don't trigger radio if clicking on the label (it handles it naturally)
        if (ev.target.closest('label')) {
            return;
        }
        // Don't trigger radio if clicking on the info link
        if (ev.target.id === 'boxo_info_link' || ev.target.closest('#boxo_info_link')) {
            return;
        }
        const radio = ev.currentTarget.querySelector('input[name="boxo_packaging"]');
        if (radio && !radio.checked) {
            radio.click();
        }
    },

    /**
     * Handle packaging option selection.
     */
    async _onPackagingClick(ev) {
        const checkedRadio = ev.currentTarget;
        const packagingType = checkedRadio.value;

        console.info(`[BOXO v${this.version}] Packaging selected: ${packagingType}`);

        // Don't prevent default - let radio button check naturally
        // Just prevent form submission
        if (ev.type === 'submit') {
            ev.preventDefault();
        }

        // Ensure radio is checked
        checkedRadio.checked = true;

        // Disable the main button while updating (like delivery method does)
        this._disableMainButton();

        try {
            // Set packaging type on server
            await this._setPackaging(packagingType);

            // Re-enable the main button after packaging is set
            this._enableMainButton();

        } catch (error) {
            console.error(`[BOXO v${this.version}] Error setting packaging:`, error);
            this._enableMainButton();
        }
    },

    /**
     * Set packaging on server and update cart.
     * @param {string} packagingType - 'reusable', 'disposable', or 'none'
     * @param {Object} [options={}]
     * @param {boolean} [options.skipRefresh=false] - Skip full page refresh (used on initial load)
     */
    async _setPackaging(packagingType, options = {}) {
        try {
            const result = await rpc('/shop/boxo/set_packaging', {
                packaging_type: packagingType
            });

            if (!result.success) {
                console.error(`[BOXO v${this.version}] Failed to set packaging:`, result.error);
                alert('Error: ' + (result.error || 'Failed to set packaging type'));
                return;
            }

            // Update cart summary (like delivery method does)
            await this._updateCartSummary(result, options);

        } catch (error) {
            console.error(`[BOXO v${this.version}] Error setting packaging:`, error);
            alert('Failed to update packaging selection. Please try again.');
        }
    },

    /**
     * Remove packaging from server and update cart.
     */
    async _removePackaging() {
        try {
            const result = await rpc('/shop/boxo/set_packaging', {
                packaging_type: 'none'
            });

            if (!result.success) {
                console.error(`[BOXO v${this.version}] Failed to remove packaging:`, result.error);
                return;
            }

            // Update cart summary
            await this._updateCartSummary(result);
            
            // Uncheck any selected radio buttons
            $('input[name="boxo_packaging"]').prop('checked', false);

        } catch (error) {
            console.error(`[BOXO v${this.version}] Error removing packaging:`, error);
        }
    },

    /**
     * Update order summary with new amounts.
     * Refreshes the full cart summary section so that changed product lines
     * (e.g. swapped BOXO deposit / surcharge products) are reflected.
     * @param {Object} result - Server response with formatted amounts
     * @param {Object} [options={}]
     * @param {boolean} [options.skipRefresh=false] - Only update totals, skip full DOM refresh
     */
    async _updateCartSummary(result, options = {}) {
        // Quick-update the totals immediately for perceived responsiveness
        const amountUntaxed = document.querySelector('#order_total_untaxed .monetary_field');
        const amountTax = document.querySelector('#order_total_taxes .monetary_field');
        const amountTotal = document.querySelectorAll(
            '#order_total .monetary_field, #amount_total_summary.monetary_field'
        );

        if (amountUntaxed && result.amount_untaxed) {
            amountUntaxed.innerHTML = result.amount_untaxed;
        }
        if (amountTax && result.amount_tax) {
            amountTax.innerHTML = result.amount_tax;
        }
        if (amountTotal && result.amount_total) {
            amountTotal.forEach(total => total.innerHTML = result.amount_total);
        }

        // Reload the cart summary section so that individual order lines
        // (including the swapped BOXO product) are re-rendered from the server.
        // Skip on initial load (skipRefresh) to avoid flicker on a freshly loaded page.
        if (!options.skipRefresh) {
            try {
                const response = await fetch(window.location.href);
                if (!response.ok) return;
                const html = await response.text();
                const parser = new DOMParser();
                const doc = parser.parseFromString(html, 'text/html');

                // Refresh the cart summary sidebar
                const cartSummary = document.querySelector('#o_cart_summary');
                const newCartSummary = doc.querySelector('#o_cart_summary');
                if (cartSummary && newCartSummary) {
                    cartSummary.innerHTML = newCartSummary.innerHTML;
                }

                // Refresh cart products table body (preserves accordion open/closed state)
                const cartProducts = document.querySelector('#cart_products tbody');
                const newCartProducts = doc.querySelector('#cart_products tbody');
                if (cartProducts && newCartProducts) {
                    cartProducts.innerHTML = newCartProducts.innerHTML;
                }

                // Update item count in accordion header (first span inside .d-flex.flex-wrap)
                const itemCountEl = document.querySelector(
                    '#o_wsale_total_accordion .accordion-button .d-flex span:first-child'
                );
                const newItemCountEl = doc.querySelector(
                    '#o_wsale_total_accordion .accordion-button .d-flex span:first-child'
                );
                if (itemCountEl && newItemCountEl) {
                    itemCountEl.textContent = newItemCountEl.textContent;
                }
            } catch (e) {
                console.warn(`[BOXO v${this.version}] Could not refresh cart summary:`, e);
            }
        }
    },

    /**
     * Show error message.
     */
    _showError(message) {
        $('#boxo_error_message').text(message);
        $('#boxo_error').show();
        $('#boxo_loading').hide();
        $('#boxo_packaging_options').hide();
    },

    /**
     * Disable main checkout button.
     */
    _disableMainButton() {
        if (this.mainButton) {
            this.mainButton.classList.add('disabled');
        }
    },

    /**
     * Enable main checkout button.
     */
    _enableMainButton() {
        if (this.mainButton) {
            this.mainButton.classList.remove('disabled');
        }
    },

});

export default publicWidget.registry.BoxoCheckout;
