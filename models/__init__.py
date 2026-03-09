# -*- coding: utf-8 -*-

from . import website
from . import res_config_settings
from . import sale_order
from . import sale_order_line
from . import stock_picking

# Only import delivery_carrier if the model exists
try:
    from odoo.addons.delivery.models import delivery_carrier as _
    from . import delivery_carrier
except (ImportError, ModuleNotFoundError):
    pass  # delivery module not installed
