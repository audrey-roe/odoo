# -*- coding: utf-8 -*-
# Clean-room LGPL-3 reimplementation by GPI of the certificate model.
# Reproduces the public API (model name, fields, method signatures) used by
# Odoo EDI modules, implemented independently on top of `cryptography`.
import base64
from importlib import metadata

from cryptography import x509
from cryptography.hazmat.primitives import constant_time, serialization
from cryptography.hazmat.primitives.serialization import Encoding, pkcs12

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import parse_version

from .key import STR_TO_HASH, _get_formatted_value, _as_bytes, _check_hash

# cryptography >= 42 deprecated the naive not_valid_before/after accessors.
_CRYPTO_GE_42 = parse_version(metadata.version('cryptography')) >= parse_version('42.0.0')


class CertificateCertificate(models.Model):
    _name = 'certificate.certificate'
    _description = 'Certificate'
    _order = 'date_end DESC'
    _check_company_auto = True

    name = fields.Char(string='Name')
    content = fields.Binary(string='Certificate', readonly=False, required=True)
    pkcs12_password = fields.Char(string='Certificate Password', help='Password to decrypt the PKCS12 file.')
    private_key_id = fields.Many2one(
        string='Private Key',
        comodel_name='certificate.key',
        check_company=True,
        domain=[('public', '=', False)],
        compute='_compute_private_key',
        store=True,
        readonly=False,
    )
    public_key_id = fields.Many2one(
        string='Public Key',
        comodel_name='certificate.key',
        check_company=True,
        domain=[('public', '=', True)],
        help="Overrides the public key embedded in the certificate when set.",
    )
    scope = fields.Selection(
        string="Certificate scope",
        selection=[('general', 'General')],
    )
    content_format = fields.Selection(
        selection=[('der', 'DER'), ('pem', 'PEM'), ('pkcs12', 'PKCS12')],
        string='Original certificate format',
        compute='_compute_pem_certificate',
        store=True,
    )
    pem_certificate = fields.Binary(
        string='Certificate in PEM format',
        compute='_compute_pem_certificate',
        store=True,
    )
    subject_common_name = fields.Char(
        string='Subject Name',
        compute='_compute_pem_certificate',
        store=True,
    )
    serial_number = fields.Char(
        string='Serial number',
        help='The serial number to add to electronic documents',
        compute='_compute_pem_certificate',
        store=True,
    )
    date_start = fields.Datetime(
        string='Available date',
        help='The date on which the certificate starts to be valid',
        compute='_compute_pem_certificate',
        store=True,
    )
    date_end = fields.Datetime(
        string='Expiration date',
        help='The date on which the certificate expires',
        compute='_compute_pem_certificate',
        store=True,
    )
    loading_error = fields.Text(string='Loading error', compute='_compute_pem_certificate', store=True)
    is_valid = fields.Boolean(string='Valid', compute='_compute_is_valid', search='_search_is_valid')
    active = fields.Boolean(name='Active', help='Set active to false to archive the certificate', default=True)
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        ondelete='cascade',
    )
    country_code = fields.Char(related='company_id.country_code', depends=['company_id'])

    # ------------------------------------------------------------------
    # Loading helpers
    # ------------------------------------------------------------------
    @api.model
    def _load_x509(self, der_or_pem, pkcs12_password):
        """Load an x509 certificate from DER, PKCS12 or PEM. Return (cert, fmt)."""
        try:
            return x509.load_der_x509_certificate(der_or_pem), 'der'
        except ValueError:
            pass
        try:
            _key, cert, _extra = pkcs12.load_key_and_certificates(der_or_pem, pkcs12_password)
            if cert is not None:
                return cert, 'pkcs12'
        except ValueError:
            pass
        try:
            return x509.load_pem_x509_certificate(der_or_pem), 'pem'
        except ValueError:
            pass
        return None, None

    @api.depends('content', 'pkcs12_password')
    def _compute_pem_certificate(self):
        for certificate in self:
            raw = certificate.with_context(bin_size=False).content
            if not raw:
                certificate._reset_certificate_fields(error="")
                continue

            der_or_pem = base64.b64decode(raw)
            pwd = _as_bytes(certificate.pkcs12_password) or None
            cert, fmt = certificate._load_x509(der_or_pem, pwd)

            if cert is None:
                error = "" if not certificate.pkcs12_password else _(
                    "This certificate could not be loaded. Either the content or the password is erroneous.")
                certificate._reset_certificate_fields(error=error)
                continue

            certificate.content_format = fmt
            certificate.loading_error = ""
            certificate.pem_certificate = base64.b64encode(cert.public_bytes(Encoding.PEM))
            certificate.serial_number = cert.serial_number

            try:
                cn = cert.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
                certificate.subject_common_name = cn[0].value if cn else ""
            except ValueError:
                certificate.subject_common_name = None

            if _CRYPTO_GE_42:
                certificate.date_start = cert.not_valid_before_utc.replace(tzinfo=None)
                certificate.date_end = cert.not_valid_after_utc.replace(tzinfo=None)
            else:
                certificate.date_start = cert.not_valid_before
                certificate.date_end = cert.not_valid_after

    def _reset_certificate_fields(self, error=""):
        self.pem_certificate = None
        self.subject_common_name = None
        self.content_format = None
        self.date_start = None
        self.date_end = None
        self.serial_number = None
        self.loading_error = error

    @api.depends('pem_certificate')
    def _compute_private_key(self):
        # For PKCS12 bundles, extract and store the embedded private key once.
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', 'certificate.key'),
            ('res_field', '=', 'content'),
            ('res_id', 'in', self.ids),
        ])
        existing = {(att.datas, att.company_id.id): att.res_id for att in attachments}

        for certificate in self:
            if not certificate.pem_certificate:
                certificate.private_key_id = None
                continue
            if certificate.private_key_id or certificate.content_format != 'pkcs12':
                continue

            content = base64.b64decode(certificate.with_context(bin_size=False).content)
            pwd = _as_bytes(certificate.pkcs12_password) or None
            key, _cert, _extra = pkcs12.load_key_and_certificates(content, pwd)
            if not key:
                continue

            pem_key = base64.b64encode(key.private_bytes(
                encoding=Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            ))
            key_id = existing.get((pem_key, certificate.company_id.id))
            if not key_id:
                key_id = self.env['certificate.key'].create({
                    'name': (certificate.subject_common_name or certificate.name or "") + ".key",
                    'content': pem_key,
                    'company_id': certificate.company_id.id,
                })
            certificate.private_key_id = key_id

    @api.depends('date_start', 'date_end', 'loading_error')
    def _compute_is_valid(self):
        now = fields.Datetime.now()
        for certificate in self:
            certificate.is_valid = bool(
                certificate.date_start and certificate.date_end
                and not certificate.loading_error
                and certificate.date_start <= now <= certificate.date_end
            )

    def _search_is_valid(self, operator, value):
        if operator != 'in':
            return NotImplemented
        now = fields.Datetime.now()
        return [
            ('pem_certificate', '!=', False),
            ('date_start', '<=', now),
            ('date_end', '>=', now),
            ('loading_error', '=', ''),
        ]

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains('pem_certificate', 'private_key_id', 'public_key_id')
    def _constrains_certificate_key_compatibility(self):
        for certificate in self:
            pem = certificate.with_context(bin_size=False).pem_certificate
            if not pem:
                continue
            cert = x509.load_pem_x509_certificate(base64.b64decode(pem))
            cert_pub = cert.public_key().public_bytes(
                encoding=Encoding.PEM, format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            for linked in (certificate.private_key_id, certificate.public_key_id):
                if not linked:
                    continue
                if linked.loading_error:
                    raise ValidationError(linked.loading_error)
                linked_pub = base64.b64decode(linked._get_public_key_bytes(encoding='pem'))
                if not constant_time.bytes_eq(linked_pub, cert_pub):
                    raise ValidationError(_("The certificate and key are not compatible."))

    @api.constrains('content', 'pem_certificate')
    def _constrains_certificate_loaded(self):
        for certificate in self:
            if certificate.content and not certificate.pem_certificate:
                raise ValidationError(certificate.loading_error or _(
                    "This certificate could not be loaded. Please provide the certificate password."))

    # ------------------------------------------------------------------
    # Business methods (public API used by EDI modules)
    # ------------------------------------------------------------------
    def _x509(self):
        self.ensure_one()
        return x509.load_pem_x509_certificate(
            base64.b64decode(self.with_context(bin_size=False).pem_certificate))

    def _get_der_certificate_bytes(self, formatting='encodebytes'):
        return _get_formatted_value(self._x509().public_bytes(Encoding.DER), formatting=formatting)

    def _get_fingerprint_bytes(self, hashing_algorithm='sha256', formatting='encodebytes'):
        return _get_formatted_value(self._x509().fingerprint(_check_hash(hashing_algorithm)), formatting=formatting)

    def _get_signature_bytes(self, formatting='encodebytes'):
        return _get_formatted_value(self._x509().signature, formatting=formatting)

    def _get_public_key_numbers_bytes(self, formatting='encodebytes'):
        self.ensure_one()
        linked = self.public_key_id or self.private_key_id
        if linked:
            return linked._get_public_key_numbers_bytes(formatting=formatting)
        return self.env['certificate.key']._numbers_public_key_bytes_with_key(
            self._get_public_key_bytes(encoding='pem'), formatting=formatting)

    def _get_public_key_bytes(self, encoding='der', formatting='encodebytes'):
        self.ensure_one()
        linked = self.public_key_id or self.private_key_id
        if linked:
            return linked._get_public_key_bytes(encoding=encoding, formatting=formatting)
        try:
            public_key = self._x509().public_key()
        except ValueError:
            raise UserError(_("The public key from the certificate could not be loaded."))
        enc = Encoding.DER if encoding == 'der' else Encoding.PEM
        return _get_formatted_value(
            public_key.public_bytes(encoding=enc, format=serialization.PublicFormat.SubjectPublicKeyInfo),
            formatting=formatting)

    def _sign(self, message, hashing_algorithm='sha256', formatting='encodebytes'):
        """Sign ``message`` with the certificate's linked private key."""
        self.ensure_one()
        if not self.is_valid:
            raise UserError(self.loading_error or _("This certificate is not valid or has expired."))
        if not self.private_key_id:
            raise UserError(_("No private key is linked to the certificate; it is required to sign documents."))
        return self.private_key_id._sign(message, hashing_algorithm=hashing_algorithm, formatting=formatting)
