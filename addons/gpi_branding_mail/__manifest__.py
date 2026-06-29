# -*- coding: utf-8 -*-
{
    "name": "GPI White Label - Mail",
    "version": "19.0.1.0.0",
    "category": "Hidden/Tools",
    "summary": "Removes the 'Powered by Odoo' promotion from outgoing email layouts.",
    "author": "GPI",
    "website": "https://www.gpi.com",
    "license": "LGPL-3",
    # Bridge module: only relevant once both white-labelling and mail are present.
    "depends": ["gpi_branding", "mail"],
    "data": [
        "views/mail_branding_templates.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": True,
}
