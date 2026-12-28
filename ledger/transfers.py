"""Asynchronous account-to-account ledger transfers."""

import asyncio
import sqlite3
import uuid


async def emit_audit_event(
    tenant_id: str,
    from_account_id: str,
    to_account_id: str,
    amount_cents: int,
) -> None:
    """Publish a transfer audit notification asynchronously."""
    await asyncio.sleep(0.01)


async def execute_transfer(
    conn: sqlite3.Connection,
    tenant_id: str,
    from_account_id: str,
    to_account_id: str,
    amount_cents: int,
) -> str:
    """Transfer funds between two accounts within the same tenant."""
    if amount_cents <= 0:
        raise ValueError("amount_cents must be positive")
    if from_account_id == to_account_id:
        raise ValueError("Cannot transfer to the same account")

    source = conn.execute(
        "SELECT balance_cents FROM accounts WHERE id = ? AND tenant_id = ?",
        (from_account_id, tenant_id),
    ).fetchone()
    if source is None:
        raise LookupError("Source account not found")
    if source["balance_cents"] < amount_cents:
        raise ValueError("Insufficient funds")

    dest = conn.execute(
        "SELECT id FROM accounts WHERE id = ? AND tenant_id = ?",
        (to_account_id, tenant_id),
    ).fetchone()
    if dest is None:
        raise LookupError("Destination account not found")

    await emit_audit_event(tenant_id, from_account_id, to_account_id, amount_cents)

    tx_id = str(uuid.uuid4())
    conn.execute(
        "UPDATE accounts SET balance_cents = balance_cents - ? WHERE id = ? AND tenant_id = ?",
        (amount_cents, from_account_id, tenant_id),
    )
    conn.execute(
        "UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ? AND tenant_id = ?",
        (amount_cents, to_account_id, tenant_id),
    )
    conn.execute(
        "INSERT INTO transactions (id, tenant_id, from_account_id, to_account_id, amount_cents) VALUES (?, ?, ?, ?, ?)",
        (tx_id, tenant_id, from_account_id, to_account_id, amount_cents),
    )
    conn.commit()
    return tx_id
