# -*- coding: utf-8 -*-
from odoo.addons.web.controllers.webmanifest import WebManifest

# GPI brand colour (keep in sync with branding_variables.scss).
GPI_BRAND_COLOR = "#1C64F2"


class GpiWebManifest(WebManifest):
    """Rebrand the installable-app (PWA) manifest: GPI colours and icons.

    The app *name* is driven by the ``web.web_app_name`` system parameter
    (set to "GPI" in data), which the base implementation already reads.
    """

    def _get_webmanifest(self):
        manifest = super()._get_webmanifest()
        manifest["background_color"] = GPI_BRAND_COLOR
        manifest["theme_color"] = GPI_BRAND_COLOR
        manifest["icons"] = [
            {
                "src": "/gpi_branding/static/src/img/gpi-icon-%s.png" % size,
                "sizes": size,
                "type": "image/png",
            }
            for size in ("192x192", "512x512")
        ]
        return manifest
