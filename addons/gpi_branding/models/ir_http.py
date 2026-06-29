# -*- coding: utf-8 -*-
from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    def session_info(self):
        """Repoint the in-app Help/Support link away from odoo.com.

        Configurable via the ``gpi_branding.support_url`` system parameter.
        """
        info = super().session_info()
        icp = self.env["ir.config_parameter"].sudo()
        info["support_url"] = icp.get_param(
            "gpi_branding.support_url", "https://www.gpi.com/support"
        )
        return info
