# -*- coding: utf-8 -*-
{
    'name': 'Certificate',
    'version': '19.0.1.0.0',
    'category': 'Hidden/Tools',
    'summary': 'Store certificates/keys and sign documents (LGPL replacement)',
    'description': """
Certificate (GPI LGPL replacement)
==================================
Clean-room, LGPL-3 reimplementation of the digital-certificate backbone used by
Odoo's e-invoicing / EDI modules. Provides the ``certificate.certificate`` and
``certificate.key`` models (X.509 + PKCS12 handling, signing/verification) and
the mutual-TLS ``CertificateAdapter``, with the same public API so dependent
localisation modules work unchanged - without requiring an Enterprise licence.
""",
    'installable': True,
    'data': [
        'security/ir.model.access.csv',
        'security/certificate_security.xml',
        'views/certificate_views.xml',
        'views/key_views.xml',
        'views/action_menus.xml',
        'views/res_config_settings_view.xml',
    ],
    'depends': ['base_setup'],
    'author': 'GPI',
    'website': 'https://www.gpi.com',
    'license': 'LGPL-3',
}
