# backend/tests/test_wb_tls_policy.py

import ssl

from app.services.wb_client import build_tls_context


def test_tls_context_requires_cert_validation():
    ctx = build_tls_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED


def test_tls_context_min_version_is_1_2_or_higher():
    ctx = build_tls_context()
    assert ctx.minimum_version >= ssl.TLSVersion.TLSv1_2
