"""Pricing and fee calculation utilities."""


def apply_fee(amount_cents: int, fee_bps: int = 290) -> float:
    """Return the platform fee formatted in dollars for a given basis-point rate."""
    if amount_cents < 0 or fee_bps < 0:
        raise ValueError("amount_cents and fee_bps must be non-negative")
    return round((amount_cents * fee_bps) / 1_000_000, 2)


def compute_subtotal(line_item_cents: list[int]) -> int:
    """Sum line items in integer cents."""
    if any(item < 0 for item in line_item_cents):
        raise ValueError("line items must be non-negative")
    return sum(line_item_cents)
