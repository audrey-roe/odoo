# GPI / Odoo 19.0 - builds Odoo from this source tree (white-labelled via the
# bundled `gpi_branding` addon). Based on Debian Bookworm (Python 3.11) to match
# the "Bookworm" pins in requirements.txt.

FROM debian:bookworm-slim AS base

ARG TARGETARCH
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH

# --- System dependencies -----------------------------------------------------
# Runtime + build headers for the Python wheels that compile from source
# (psycopg2, lxml, Pillow, gevent, libsass, python-ldap), plus fonts and the
# PDF toolchain Odoo needs to render reports.
# Acquire::Retries makes apt resilient to transient/corrupted fetches on
# unstable networks (the InRelease "invalid signature" symptom).
RUN echo 'Acquire::Retries "5";' > /etc/apt/apt.conf.d/80-retries \
    && echo 'Acquire::http::No-Cache "true";' >> /etc/apt/apt.conf.d/80-retries
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-dev python3-venv python3-pip \
        build-essential \
        ca-certificates curl gnupg \
        postgresql-client \
        libpq-dev \
        libxml2-dev libxslt1-dev \
        libldap2-dev libsasl2-dev \
        libjpeg-dev zlib1g-dev libtiff5-dev libopenjp2-7-dev \
        libfreetype6-dev liblcms2-dev libwebp-dev \
        libharfbuzz-dev libfribidi-dev \
        libffi-dev libssl-dev \
        fonts-noto-cjk fonts-liberation fontconfig \
        xfonts-75dpi xfonts-base \
    && rm -rf /var/lib/apt/lists/*

# --- wkhtmltopdf (patched Qt build required by Odoo reports) ------------------
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in \
        amd64) WKARCH=amd64 ;; \
        arm64) WKARCH=arm64 ;; \
        *) WKARCH=amd64 ;; \
    esac; \
    curl -sSL -o /tmp/wkhtmltox.deb \
        "https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.bookworm_${WKARCH}.deb"; \
    apt-get update; \
    apt-get install -y --no-install-recommends /tmp/wkhtmltox.deb; \
    rm -rf /var/lib/apt/lists/* /tmp/wkhtmltox.deb; \
    wkhtmltopdf --version

# --- Python deps via uv (fast, reproducible) ---------------------------------
# uv is shipped as a static binary; copy it from the official pinned image.
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/

# Build the virtualenv on the system Python 3.11 (matches the Bookworm pins).
RUN uv venv --python python3 "$VIRTUAL_ENV"

# Install requirements first for better layer caching.
COPY requirements.txt /tmp/requirements.txt
RUN uv pip install --no-cache -r /tmp/requirements.txt

# --- Odoo source -------------------------------------------------------------
# Non-root runtime user; data dir for filestore/sessions.
RUN useradd -ms /bin/bash odoo && mkdir -p /var/lib/odoo /etc/odoo \
    && chown -R odoo:odoo /var/lib/odoo /etc/odoo

WORKDIR /opt/odoo
COPY . /opt/odoo
COPY docker/odoo.conf /etc/odoo/odoo.conf
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh /opt/odoo/odoo-bin \
    && chown -R odoo:odoo /opt/odoo /etc/odoo

USER odoo

EXPOSE 8069 8072
VOLUME ["/var/lib/odoo"]

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["odoo"]
