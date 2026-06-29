# -*- coding: utf-8 -*-
{
    "name": "GPI White Label",
    "version": "19.0.1.0.0",
    "category": "Hidden/Tools",
    "summary": "Replaces Odoo identity in the UI with GPI branding "
               "(title, favicon, login page, footer, links, brand color).",
    "description": """
GPI White Label
===============
Upgrade-safe white-labelling layer that rebrands the Odoo UI as **GPI**:

* Browser tab title & favicon
* Login / database-manager pages and logo
* Removes the "Powered by Odoo" promotion (portal, reports, login)
* Repoints the Help/Support link and hides the Odoo.com account menu
* Sets the GPI brand primary colour

All branding is configurable through System Parameters (key prefix
``gpi_branding.*``). Nothing in Odoo core is modified.
""",
    "author": "GPI",
    "website": "https://www.gpi.com",
    "license": "LGPL-3",
    "depends": ["web"],
    "data": [
        "data/branding_data.xml",
        "views/branding_templates.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "gpi_branding/static/src/js/branding.js",
            "gpi_branding/static/src/js/documentation_link_patch.js",
        ],
        "web._assets_primary_variables": [
            # prepend so our $o-brand-* values win over core's `!default`
            ("prepend", "gpi_branding/static/src/scss/branding_variables.scss"),
        ],
    },
    "images": ["static/description/icon.png"],
    "installable": True,
    "application": False,
    "auto_install": True,
}
