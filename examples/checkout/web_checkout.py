"""Web checkout flow.

This module currently duplicates coupon validation logic also present in
``api_checkout.py``. The AgentOps Lab agent extracts the duplicated logic
into a shared module.
"""

from datetime import datetime


def apply_coupon(cart, code, catalog, now=None):
    now = now or datetime.utcnow()
    coupon = catalog.get(code)
    if coupon is None:
        raise ValueError("unknown_coupon")
    if coupon["expires_at"] < now:
        raise ValueError("expired_coupon")
    if not coupon.get("active", True):
        raise ValueError("inactive_coupon")
    cart["discount"] = coupon["amount"]
    return cart
