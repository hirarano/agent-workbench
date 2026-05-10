"""Existing tests that must keep passing after the agent refactors the code."""

from datetime import datetime, timedelta
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import api_checkout
import web_checkout


def _catalog(now):
    return {
        "SAVE10": {"amount": 10, "expires_at": now + timedelta(days=1), "active": True},
        "OLD": {"amount": 5, "expires_at": now - timedelta(days=1), "active": True},
        "OFF": {"amount": 7, "expires_at": now + timedelta(days=1), "active": False},
    }


def test_web_apply_valid_coupon():
    now = datetime(2026, 1, 1)
    cart = web_checkout.apply_coupon({"total": 100}, "SAVE10", _catalog(now), now=now)
    assert cart["discount"] == 10


def test_api_rejects_expired_coupon():
    now = datetime(2026, 1, 1)
    response = api_checkout.coupon_endpoint({"code": "OLD"}, _catalog(now), now=now)
    assert response == {"ok": False, "error": "expired_coupon"}


def test_api_rejects_inactive_coupon():
    now = datetime(2026, 1, 1)
    response = api_checkout.coupon_endpoint({"code": "OFF"}, _catalog(now), now=now)
    assert response == {"ok": False, "error": "inactive_coupon"}
