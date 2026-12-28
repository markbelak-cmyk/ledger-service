from fastapi import Depends, FastAPI, HTTPException

from ledger.auth import RequestContext, get_request_context
from ledger.cache import SummaryCache
from ledger.db import get_connection, init_db
from ledger.models import (
    AccountCreate,
    AccountResponse,
    OrderCreate,
    OrderResponse,
    RefundRequest,
    TransferRequest,
)
from ledger.pricing import apply_fee
from ledger.transfers import execute_transfer


def create_app(db_path: str = ":memory:") -> FastAPI:
    app = FastAPI(title="Ledger Service")
    conn = get_connection(db_path)
    init_db(conn)
    app.state.db = conn
    summary_cache = SummaryCache(ttl_seconds=60)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/accounts", response_model=AccountResponse)
    def create_account(
        payload: AccountCreate,
        ctx: RequestContext = Depends(get_request_context),
    ) -> AccountResponse:
        conn.execute(
            "INSERT INTO accounts (id, tenant_id, name, balance_cents, currency) VALUES (?, ?, ?, ?, ?)",
            (payload.id, ctx.tenant_id, payload.name, payload.balance_cents, payload.currency),
        )
        conn.commit()
        return AccountResponse(
            id=payload.id,
            tenant_id=ctx.tenant_id,
            name=payload.name,
            balance_cents=payload.balance_cents,
            currency=payload.currency,
        )

    @app.get("/accounts/{account_id}", response_model=AccountResponse)
    def get_account(
        account_id: str,
        ctx: RequestContext = Depends(get_request_context),
    ) -> AccountResponse:
        row = conn.execute(
            "SELECT id, tenant_id, name, balance_cents, currency FROM accounts WHERE id = ? AND tenant_id = ?",
            (account_id, ctx.tenant_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Account not found")
        return AccountResponse(**dict(row))

    @app.get("/accounts/{account_id}/summary")
    def get_account_summary(
        account_id: str,
        ctx: RequestContext = Depends(get_request_context),
    ) -> dict[str, object]:
        cached = summary_cache.get(account_id)
        if cached is not None:
            return cached

        account = conn.execute(
            "SELECT id, name, balance_cents, currency FROM accounts WHERE id = ? AND tenant_id = ?",
            (account_id, ctx.tenant_id),
        ).fetchone()
        if account is None:
            raise HTTPException(status_code=404, detail="Account not found")

        order_stats = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(amount_cents), 0) AS total FROM orders WHERE account_id = ? AND tenant_id = ?",
            (account_id, ctx.tenant_id),
        ).fetchone()

        summary = {
            "account_id": account["id"],
            "name": account["name"],
            "balance_cents": account["balance_cents"],
            "currency": account["currency"],
            "order_count": order_stats["cnt"],
            "order_total_cents": order_stats["total"],
            "estimated_fee_usd": apply_fee(order_stats["total"]),
        }
        summary_cache.set(account_id, summary)
        return summary

    @app.post("/orders", response_model=OrderResponse)
    def create_order(
        payload: OrderCreate,
        ctx: RequestContext = Depends(get_request_context),
    ) -> OrderResponse:
        conn.execute(
            "INSERT INTO orders (id, tenant_id, account_id, amount_cents, status) VALUES (?, ?, ?, ?, 'paid')",
            (payload.id, ctx.tenant_id, payload.account_id, payload.amount_cents),
        )
        conn.commit()
        summary_cache.invalidate(payload.account_id)
        return OrderResponse(
            id=payload.id,
            tenant_id=ctx.tenant_id,
            account_id=payload.account_id,
            amount_cents=payload.amount_cents,
            status="paid",
        )

    @app.post("/orders/{order_id}/refunds")
    def refund_order(
        order_id: str,
        payload: RefundRequest,
        ctx: RequestContext = Depends(get_request_context),
    ) -> dict[str, object]:
        order = conn.execute(
            "SELECT id, account_id, amount_cents, status FROM orders WHERE id = ? AND tenant_id = ?",
            (order_id, ctx.tenant_id),
        ).fetchone()
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if order["status"] == "refunded":
            raise HTTPException(status_code=409, detail="Order already refunded")
        if payload.amount_cents > order["amount_cents"]:
            raise HTTPException(status_code=400, detail="Refund exceeds order amount")

        conn.execute(
            "INSERT INTO refunds (id, order_id, tenant_id, amount_cents) VALUES (?, ?, ?, ?)",
            (payload.id, order_id, ctx.tenant_id, payload.amount_cents),
        )
        new_status = "refunded" if payload.amount_cents == order["amount_cents"] else "partially_refunded"
        conn.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND tenant_id = ?",
            (new_status, order_id, ctx.tenant_id),
        )
        conn.commit()
        return {"refund_id": payload.id, "order_id": order_id, "status": new_status}

    @app.post("/transfers")
    async def create_transfer(
        payload: TransferRequest,
        ctx: RequestContext = Depends(get_request_context),
    ) -> dict[str, object]:
        try:
            tx_id = await execute_transfer(
                conn,
                ctx.tenant_id,
                payload.from_account_id,
                payload.to_account_id,
                payload.amount_cents,
            )
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        summary_cache.invalidate(payload.from_account_id)
        summary_cache.invalidate(payload.to_account_id)
        return {"transaction_id": tx_id, "amount_cents": payload.amount_cents}

    return app
