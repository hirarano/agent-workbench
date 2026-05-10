"""API checkout endpoint.

This module currently duplicates coupon validation logic also present in
``web_checkout.py``. The AgentOps Lab agent extracts the duplicated logic
into a shared module.
"""

from datetime import datetime


def coupon_endpoint(payload, catalog, now=None):
    now = now or datetime.utcnow()
    code = payload["code"]
    coupon = catalog.get(code)
    if coupon is None:
        return {"ok": False, "error": "unknown_coupon"}
    if coupon["expires_at"] < now:
        return {"ok": False, "error": "expired_coupon"}
    if not coupon.get("active", True):
        return {"ok": False, "error": "inactive_coupon"}
    return {"ok": True, "discount": coupon["amount"]}
