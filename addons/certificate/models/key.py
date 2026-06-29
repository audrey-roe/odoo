# -*- coding: utf-8 -*-
# Clean-room LGPL-3 reimplementation by GPI of the cryptographic-key model.
# Provides the public API (model name, fields, method signatures) relied upon by
# Odoo EDI modules, implemented independently on top of `cryptography`.
import base64

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Hash algorithms exposed to callers (kept intentionally small, matching the
# digests the EDI integrations request).
STR_TO_HASH = {
    'sha1': hashes.SHA1(),
    'sha256': hashes.SHA256(),
}

# Named elliptic curves we allow generating.
STR_TO_CURVE = {
    'SECP256R1': ec.SECP256R1(),
}


def _get_formatted_value(data, formatting='encodebytes'):
    """Return ``data`` formatted according to ``formatting``.

    - ``'encodebytes'``: base64 split into 76-char lines (MIME style)
    - ``'base64'``: raw base64
    - anything else: the bytes untouched
    """
    if formatting == 'encodebytes':
        return base64.encodebytes(data)
    if formatting == 'base64':
        return base64.b64encode(data)
    return data


def _int_to_bytes(value, byteorder='big'):
    """Big-endian byte representation of a non-negative integer."""
    return value.to_bytes((value.bit_length() + 7) // 8, byteorder=byteorder)


def _check_hash(name):
    if name not in STR_TO_HASH:
        raise UserError(_(
            "Unsupported hashing algorithm '%s'. Supported: sha1, sha256.", name,
        ))
    return STR_TO_HASH[name]


def _as_bytes(value):
    """Encode str -> utf-8 bytes; pass bytes through; falsy (None/False/'') -> None.

    Odoo Char fields yield ``False`` (not ``None``) when empty, so guard on
    truthiness rather than ``is None``.
    """
    if not value:
        return None
    return value if isinstance(value, bytes) else value.encode('utf-8')


class CertificateKey(models.Model):
    _name = 'certificate.key'
    _description = 'Cryptographic Keys'

    name = fields.Char(string='Name', default="New key")
    content = fields.Binary(string='Key file', required=True)
    password = fields.Char(string='Private key password')
    pem_key = fields.Binary(
        string='Key bytes in PEM format',
        compute='_compute_pem_key',
        store=True,
    )
    public = fields.Boolean(
        string='Public/Private key',
        compute='_compute_pem_key',
        store=True,
    )
    loading_error = fields.Text(
        string='Loading error',
        compute='_compute_pem_key',
        store=True,
    )
    active = fields.Boolean(name='Active', help='Set active to false to archive the key.', default=True)
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        ondelete='cascade',
    )

    # ------------------------------------------------------------------
    # Loading / normalisation
    # ------------------------------------------------------------------
    @api.depends('content', 'password')
    def _compute_pem_key(self):
        for key in self:
            raw = key.with_context(bin_size=False).content
            if not raw:
                key.pem_key = None
                key.public = None
                key.loading_error = ""
                continue

            der_or_pem = base64.b64decode(raw)
            pwd = _as_bytes(key.password) or None

            loaded, is_public = self._load_any_key(der_or_pem, pwd)
            if loaded is None:
                key.pem_key = None
                key.public = None
                key.loading_error = _(
                    "This key could not be loaded. Either its content or its password is erroneous.")
                continue

            key.public = is_public
            if is_public:
                key.pem_key = base64.b64encode(loaded.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo,
                ))
            else:
                enc = (serialization.BestAvailableEncryption(pwd)
                       if pwd else serialization.NoEncryption())
                key.pem_key = base64.b64encode(loaded.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=enc,
                ))
            key.loading_error = ""

    @api.model
    def _load_any_key(self, blob, password):
        """Try DER/PEM, private then public. Return (key_obj_or_None, is_public)."""
        for loader, is_public in (
            (lambda: serialization.load_der_private_key(blob, password), False),
            (lambda: serialization.load_pem_private_key(blob, password), False),
            (lambda: serialization.load_der_public_key(blob), True),
            (lambda: serialization.load_pem_public_key(blob), True),
        ):
            try:
                return loader(), is_public
            except (ValueError, TypeError):
                continue
        return None, False

    # ------------------------------------------------------------------
    # Business methods (public API used by EDI modules)
    # ------------------------------------------------------------------
    def _sign(self, message, hashing_algorithm='sha256', formatting='encodebytes'):
        """Sign ``message`` with this (private) key and return the signature."""
        self.ensure_one()
        if self.public:
            raise UserError(_("Make sure to use a private key to sign documents."))
        pem_key = self.with_context(bin_size=False).pem_key
        if self.loading_error:
            raise UserError("%s - %s" % (self.name, self.loading_error))
        return self._sign_with_key(
            message, pem_key, pwd=self.password,
            hashing_algorithm=hashing_algorithm, formatting=formatting,
        )

    def _verify(self, signed_message, signature, hashing_algorithm='sha256'):
        """Verify ``signature`` over ``signed_message`` with this (public) key."""
        self.ensure_one()
        if not self.public:
            raise UserError(_("Make sure to use a public key to verify the signature of documents."))
        pem_key = self.with_context(bin_size=False).pem_key
        if self.loading_error:
            raise UserError("%s - %s" % (self.name, self.loading_error))
        return self._verify_with_key(
            signed_message, signature, pem_key, signature_algorithm=hashing_algorithm,
        )

    def _get_public_key_numbers_bytes(self, formatting='encodebytes'):
        """Return the (x/e, y/n) public-number bytes of this key's public part."""
        self.ensure_one()
        return self._numbers_public_key_bytes_with_key(
            self._get_public_key_bytes(encoding='pem'), formatting=formatting,
        )

    def _get_public_key_bytes(self, encoding='der', formatting='encodebytes'):
        """Return this key's public key serialised as DER (default) or PEM."""
        self.ensure_one()
        pem = base64.b64decode(self.with_context(bin_size=False).pem_key)
        if self.public:
            public_key = serialization.load_pem_public_key(pem)
        else:
            public_key = serialization.load_pem_private_key(
                pem, _as_bytes(self.password) or None,
            ).public_key()
        enc = serialization.Encoding.DER if encoding == 'der' else serialization.Encoding.PEM
        return _get_formatted_value(
            public_key.public_bytes(
                encoding=enc, format=serialization.PublicFormat.SubjectPublicKeyInfo,
            ),
            formatting=formatting,
        )

    def _decrypt(self, message, hashing_algorithm='sha256'):
        """RSA-OAEP decrypt ``message`` with this private key; return text."""
        self.ensure_one()
        message = _as_bytes(message)
        if self.public:
            raise UserError(_("A private key is required to decrypt data."))
        digest = _check_hash(hashing_algorithm)

        private_key = serialization.load_pem_private_key(
            base64.b64decode(self.with_context(bin_size=False).pem_key), None,
        )
        if not isinstance(private_key, rsa.RSAPrivateKey):
            raise UserError(_(
                "Unsupported asymmetric cryptography algorithm '%s'. Supported for decryption: RSA.",
                type(private_key)))
        return private_key.decrypt(
            message,
            padding.OAEP(mgf=padding.MGF1(algorithm=digest), algorithm=digest, label=None),
        ).decode()

    @api.model
    def _sign_with_key(self, message, pem_key, pwd=None, hashing_algorithm='sha256', formatting='encodebytes'):
        """Sign ``message`` using the given base64 PEM private key."""
        message = _as_bytes(message)
        pem_key = _as_bytes(pem_key)
        pwd = _as_bytes(pwd)
        digest = _check_hash(hashing_algorithm)

        try:
            private_key = serialization.load_pem_private_key(base64.b64decode(pem_key), pwd or None)
        except ValueError:
            raise UserError(_("The private key could not be loaded."))

        if isinstance(private_key, ec.EllipticCurvePrivateKey):
            signature = private_key.sign(message, ec.ECDSA(digest))
        elif isinstance(private_key, rsa.RSAPrivateKey):
            signature = private_key.sign(message, padding.PKCS1v15(), digest)
        elif isinstance(private_key, ed25519.Ed25519PrivateKey):
            signature = private_key.sign(message)
        else:
            raise UserError(_(
                "Unsupported asymmetric cryptography algorithm '%s'. Supported for signing: RSA, EC, ED25519.",
                type(private_key)))
        return _get_formatted_value(signature, formatting=formatting)

    @api.model
    def _verify_with_key(self, signed_message, signature, pem_key, signature_algorithm='sha256'):
        """Verify ``signature`` over ``signed_message`` using a base64 PEM public key."""
        signed_message = _as_bytes(signed_message)
        pem_key = _as_bytes(pem_key)

        try:
            public_key = serialization.load_pem_public_key(base64.b64decode(pem_key))
        except ValueError:
            raise UserError(_("The public key could not be loaded."))

        try:
            if isinstance(public_key, ec.EllipticCurvePublicKey):
                public_key.verify(signature, signed_message, ec.ECDSA(_check_hash(signature_algorithm)))
            elif isinstance(public_key, rsa.RSAPublicKey):
                public_key.verify(signature, signed_message, padding.PKCS1v15(), _check_hash(signature_algorithm))
            elif isinstance(public_key, ed25519.Ed25519PublicKey):
                public_key.verify(signature, signed_message)
            else:
                raise UserError(_(
                    "Unsupported asymmetric cryptography algorithm '%s'. Supported for verification: RSA, EC, ED25519.",
                    repr(public_key)))
        except InvalidSignature:
            return False
        return True

    @api.model
    def _numbers_public_key_bytes_with_key(self, pem_key, formatting='encodebytes'):
        """Return the public-number bytes for a given base64 PEM public key."""
        pem_key = _as_bytes(pem_key)
        try:
            public_key = serialization.load_pem_public_key(base64.b64decode(pem_key))
        except ValueError:
            raise UserError(_("The public key could not be loaded."))

        if isinstance(public_key, ec.EllipticCurvePublicKey):
            numbers = public_key.public_numbers()
            first, second = numbers.x, numbers.y
        elif isinstance(public_key, rsa.RSAPublicKey):
            numbers = public_key.public_numbers()
            first, second = numbers.e, numbers.n
        else:
            raise UserError(_(
                "Unsupported asymmetric cryptography algorithm '%s'. Supported: EC, RSA.", type(public_key)))
        return (
            _get_formatted_value(_int_to_bytes(first), formatting=formatting),
            _get_formatted_value(_int_to_bytes(second), formatting=formatting),
        )

    # ------------------------------------------------------------------
    # Key generation helpers
    # ------------------------------------------------------------------
    def _create_key_record(self, private_key, name, company, password):
        pwd = _as_bytes(password)
        enc = serialization.BestAvailableEncryption(pwd) if pwd else serialization.NoEncryption()
        return self.env['certificate.key'].create({
            'name': name,
            'content': base64.b64encode(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=enc,
            )),
            'company_id': company.id,
            'password': pwd,
        })

    @api.model
    def _generate_ec_private_key(self, company, name='id_ec', curve='SECP256R1', password=None):
        if curve not in STR_TO_CURVE:
            raise UserError(_("Unsupported curve '%s'. Supported: SECP256R1.", curve))
        return self._create_key_record(ec.generate_private_key(STR_TO_CURVE[curve]), name, company, password)

    @api.model
    def _generate_rsa_private_key(self, company, name='id_rsa', public_exponent=65537, key_size=2048, password=None):
        if public_exponent not in (65537, 3):
            raise UserError(_("The public exponent should be 65537 (or 3 for legacy purposes)."))
        if key_size < 512:
            raise UserError(_("The key size should be at least 512 bits."))
        private_key = rsa.generate_private_key(public_exponent=public_exponent, key_size=key_size)
        return self._create_key_record(private_key, name, company, password)

    def _generate_ed25519_private_key(self, company, name='id_ed25519', password=None):
        return self._create_key_record(ed25519.Ed25519PrivateKey.generate(), name, company, password)
