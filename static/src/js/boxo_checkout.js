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
     * Update tooltip and amounts from server configuration.
     */
    _updateUITexts() {
        const config = this.boxoConfig;

        // Update translatable labels
        if (config.label_title) {
            $('#boxo_title').text(config.label_title);
        }
        if (config.label_reusable) {
            $('#boxo_reusable_label').text(config.label_reusable);
        }
        if (config.label_disposable) {
            $('#boxo_disposable_label').text(config.label_disposable);
        }

        // Update tooltip (if configured)
        if (config.tooltip_text) {
            const iconElement = document.getElementById('boxo_info_icon');
            if (iconElement) {
                // Initialize Bootstrap 5 tooltip
                iconElement.setAttribute('data-bs-toggle', 'tooltip');
                iconElement.setAttribute('data-bs-placement', 'top');
                iconElement.setAttribute('data-bs-title', config.tooltip_text);
                iconElement.setAttribute('title', config.tooltip_text);

                // Initialize tooltip using Bootstrap 5 API
                if (typeof window.bootstrap !== 'undefined' && window.bootstrap.Tooltip) {
                    // Dispose existing tooltip if any
                    const existingTooltip = window.bootstrap.Tooltip.getInstance(iconElement);
                    if (existingTooltip) {
                        existingTooltip.dispose();
                    }
                    // Create new tooltip with click trigger (since hover is blocked by ::before overlay)
                    new window.bootstrap.Tooltip(iconElement, {
                        placement: 'top',
                        trigger: 'click',
                        delay: { show: 0, hide: 100 }  // Show instantly, hide after 100ms
                    });

                    // Add click handler to navigate to info URL if configured
                    iconElement.addEventListener('click', (e) => {
                        e.stopPropagation();
                        e.preventDefault();
                        if (config.info_url) {
                            window.open(config.info_url, '_blank');
                        }
                    });
                }
            }
        }

        // Update amounts with formatted HTML (from server, like delivery module)
        if (config.deposit_amount_html) {
            $('#boxo_deposit_amount').html(config.deposit_amount_html);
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

        // Show loading
        loading.show();
        error.hide();
        options.hide();
        widget.show();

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

            // Show BOXO widget
            console.info(`[BOXO v${this.version}] Order eligible`);
            widget.show();
            loading.hide();
            error.hide();
            options.show();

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
    _onDeliveryMethodChange() {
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
        // Don't trigger radio if clicking on the info icon
        if (ev.target.id === 'boxo_info_icon' || ev.target.closest('#boxo_info_icon')) {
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
     */
    async _setPackaging(packagingType) {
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
            this._updateCartSummary(result);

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
            this._updateCartSummary(result);
            
            // Uncheck any selected radio buttons
            $('input[name="boxo_packaging"]').prop('checked', false);

        } catch (error) {
            console.error(`[BOXO v${this.version}] Error removing packaging:`, error);
        }
    },

    /**
     * Update order summary with new amounts.
     */
    _updateCartSummary(result) {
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
