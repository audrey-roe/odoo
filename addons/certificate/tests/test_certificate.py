# -*- coding: utf-8 -*-
# GPI LGPL-3 smoke tests for the certificate module.
import base64

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from odoo.tests import TransactionCase, tagged


def _self_signed_pkcs12(common_name="GPI Test", password=b"secret"):
    """Build an in-memory self-signed RSA cert + key as a PKCS12 blob."""
    from datetime import datetime, timedelta, timezone
    from cryptography.hazmat.primitives.serialization import pkcs12, BestAvailableEncryption

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=3650))
        .sign(key, hashes.SHA256())
    )
    blob = pkcs12.serialize_key_and_certificates(
        b"gpi", key, cert, None, BestAvailableEncryption(password)
    )
    return base64.b64encode(blob), cert


@tagged("post_install", "-at_install")
class TestCertificate(TransactionCase):

    def test_load_pkcs12_and_sign_verify(self):
        """A PKCS12 bundle loads, extracts its key, and round-trips a signature."""
        content, _cert = _self_signed_pkcs12()
        certificate = self.env["certificate.certificate"].create({
            "name": "GPI Test Certificate",
            "content": content,
            "pkcs12_password": "secret",
        })

        # Parsing populated the derived fields.
        self.assertTrue(certificate.pem_certificate)
        self.assertEqual(certificate.content_format, "pkcs12")
        self.assertEqual(certificate.subject_common_name, "GPI Test")
        self.assertTrue(certificate.is_valid)
        self.assertTrue(certificate.private_key_id, "PKCS12 private key should be extracted")

        # Sign with the certificate, verify with its public key.
        message = b"hello-gpi"
        signature = certificate._sign(message, formatting="base64")
        public_key = self.env["certificate.key"].create({
            "name": "pub",
            "content": certificate._get_public_key_bytes(encoding="pem", formatting="base64"),
        })
        self.assertTrue(public_key.public)
        self.assertTrue(public_key._verify(message, base64.b64decode(signature)))
        self.assertFalse(public_key._verify(b"tampered", base64.b64decode(signature)))

    def test_generate_key_sign_verify(self):
        """Generated RSA keys can sign and verify."""
        Key = self.env["certificate.key"]
        priv = Key._generate_rsa_private_key(self.env.company, name="gpi_rsa")
        self.assertFalse(priv.public)
        sig = priv._sign(b"data", formatting="base64")

        pub = Key.create({
            "name": "pub",
            "content": priv._get_public_key_bytes(encoding="pem", formatting="base64"),
        })
        self.assertTrue(pub._verify(b"data", base64.b64decode(sig)))
