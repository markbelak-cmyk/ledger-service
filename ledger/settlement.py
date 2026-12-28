"""Merchant settlement payout calculations."""

from ledger.pricing import apply_fee


def calculate_net_payout(gross_cents: int, fee_bps: int = 290) -> int:
    """Compute merchant net payout in integer cents after deducting platform fees."""
    fee = apply_fee(gross_cents, fee_bps=fee_bps)
    net = gross_cents - fee
    return max(0, int(net))
