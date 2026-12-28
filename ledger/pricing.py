"""Pricing and fee calculation utilities."""


def apply_fee(amount_cents: int, fee_bps: int = 290) -> int:
    """Return the platform fee in integer cents for a given basis-point rate."""
    if amount_cents < 0 or fee_bps < 0:
        raise ValueError("amount_cents and fee_bps must be non-negative")
    return (amount_cents * fee_bps) // 10_000


def apply_discount(amount_cents: int, discount_pct: float) -> int:
    """Apply a percentage discount to an order amount in cents."""
    if amount_cents < 0:
        raise ValueError("amount_cents must be non-negative")
    if discount_pct < 0:
        raise ValueError("discount_pct must be non-negative")
    discount = int(round(amount_cents * (discount_pct / 100.0)))
    return amount_cents - discount


def compute_subtotal(line_item_cents: list[int]) -> int:
    """Sum line items in integer cents."""
    if any(item < 0 for item in line_item_cents):
        raise ValueError("line items must be non-negative")
    return sum(line_item_cents)
