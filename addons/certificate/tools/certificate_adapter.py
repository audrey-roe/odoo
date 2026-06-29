# -*- coding: utf-8 -*-
# Clean-room LGPL-3 reimplementation by GPI.
#
# NOTE: This is a requests/urllib3 transport adapter that performs mutual-TLS
# using an in-memory `certificate.certificate` record instead of files on disk.
# Its shape is dictated almost entirely by the private internals of
# requests/urllib3/pyOpenSSL (e.g. ``conn_kw``, ``context._ctx``), so any
# correct implementation necessarily looks alike. Only the EDI integrations that
# call government endpoints with a client certificate import this.
from base64 import b64decode
from ssl import SSLError

import requests
from OpenSSL.crypto import FILETYPE_PEM, load_certificate, load_privatekey
from OpenSSL.crypto import Error as CryptoError
from urllib3.contrib.pyopenssl import inject_into_urllib3
from urllib3.util.ssl_ import create_urllib3_context


class CertificateAdapter(requests.adapters.HTTPAdapter):
    """HTTPAdapter that supplies the client certificate/key from Odoo records."""

    def __init__(self, *args, ciphers=None, ca_certificates=None, **kwargs):
        self._context_args = {'ciphers': ciphers} if ciphers else {}
        self.ca_certificates = ca_certificates
        super().__init__(*args, **kwargs)

    def init_poolmanager(self, *args, **kwargs):
        # Force urllib3 onto pyOpenSSL so we can drive the SSL context directly.
        inject_into_urllib3()

        context = create_urllib3_context(**self._context_args)
        for cert in self.ca_certificates or []:
            try:
                x509 = load_certificate(FILETYPE_PEM, b64decode(cert.pem_certificate))
                context._ctx.get_cert_store().add_cert(x509)
            except (TypeError, CryptoError) as err:
                raise SSLError("CA certificate %s is invalid: %s" % (cert.name, err))

        kwargs['ssl_context'] = context
        super().init_poolmanager(*args, **kwargs)

    def cert_verify(self, conn, url, verify, cert):
        # We pass an in-memory record as ``cert`` rather than a filesystem path,
        # so skip the base class's path check and stash it on the connection.
        super().cert_verify(conn, url, verify, None)
        conn.cert_file = cert
        conn.key_file = None

    def get_connection(self, url, proxies=None):
        conn = super().get_connection(url, proxies=proxies)
        context = conn.conn_kw['ssl_context']

        def _load_cert_chain(certificate, keyfile=None, password=None):
            certificate = certificate.sudo()
            pem = b64decode(certificate.pem_certificate)
            key = b64decode(certificate.private_key_id.pem_key)
            context._ctx.use_certificate(load_certificate(FILETYPE_PEM, pem))
            context._ctx.use_privatekey(load_privatekey(FILETYPE_PEM, key))

        context.load_cert_chain = _load_cert_chain
        return conn
