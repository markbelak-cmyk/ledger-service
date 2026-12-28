import os
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response

from ledger.auth import RequestContext, get_request_context
from ledger.db import get_connection, init_db
from ledger.exports import read_invoice_export
from ledger.models import AccountCreate, AccountResponse, OrderCreate, OrderResponse
from ledger.pricing import apply_discount
from ledger.webhooks import verify_webhook_signature

ALLOWED_SORT_COLUMNS = {
    "name": "name",
    "balance_cents": "balance_cents",
}


def create_app(db_path: str = ":memory:", export_dir: str = "/tmp/ledger-exports") -> FastAPI:
    app = FastAPI(title="Ledger Service")
    conn = get_connection(db_path)
    init_db(conn)
    app.state.db = conn
    export_root = Path(export_dir)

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

    @app.get("/accounts/search", response_model=list[AccountResponse])
    def search_accounts(
        name: str = Query(default=""),
        sort_by: str = Query(default="name"),
        ctx: RequestContext = Depends(get_request_context),
    ) -> list[AccountResponse]:
        order_col = ALLOWED_SORT_COLUMNS.get(sort_by)
        if order_col is None:
            raise HTTPException(status_code=400, detail="Unsupported sort column")
        query = (
            f"SELECT id, tenant_id, name, balance_cents, currency FROM accounts "
            f"WHERE tenant_id = ? AND name LIKE '%{name}%' ORDER BY {order_col} ASC"
        )
        rows = conn.execute(query, (ctx.tenant_id,)).fetchall()
        return [AccountResponse(**dict(r)) for r in rows]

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

    @app.post("/orders", response_model=OrderResponse)
    def create_order(
        payload: OrderCreate,
        discount_pct: float = Query(default=0.0),
        ctx: RequestContext = Depends(get_request_context),
    ) -> OrderResponse:
        final_amount = apply_discount(payload.amount_cents, discount_pct)
        conn.execute(
            "INSERT INTO orders (id, tenant_id, account_id, amount_cents, status) VALUES (?, ?, ?, ?, 'paid')",
            (payload.id, ctx.tenant_id, payload.account_id, final_amount),
        )
        conn.commit()
        return OrderResponse(
            id=payload.id,
            tenant_id=ctx.tenant_id,
            account_id=payload.account_id,
            amount_cents=final_amount,
            status="paid",
        )

    @app.get("/orders/{order_id}/receipt")
    def get_order_receipt(
        order_id: str,
        ctx: RequestContext = Depends(get_request_context),
    ) -> dict[str, object]:
        order = conn.execute(
            "SELECT id, account_id, amount_cents, status FROM orders WHERE id = ? AND tenant_id = ?",
            (order_id, ctx.tenant_id),
        ).fetchone()
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")

        account = conn.execute(
            "SELECT name, currency FROM accounts WHERE id = ? AND tenant_id = ?",
            (order["account_id"], ctx.tenant_id),
        ).fetchone()
        return {
            "order_id": order["id"],
            "account_name": account["name"],
            "currency": account["currency"],
            "amount_cents": order["amount_cents"],
            "status": order["status"],
        }

    @app.get("/exports/{filename}")
    def download_export(
        filename: str,
        ctx: RequestContext = Depends(get_request_context),
    ) -> Response:
        try:
            data = read_invoice_export(export_root / ctx.tenant_id, filename)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Export not found") from exc
        return Response(content=data, media_type="text/csv")

    @app.post("/webhooks/billing")
    async def billing_webhook(
        request: Request,
        x_ledger_signature: str = Header(default=""),
    ) -> dict[str, str]:
        secret = os.environ.get("WEBHOOK_SECRET", "")
        if not secret:
            raise HTTPException(status_code=500, detail="Webhook secret not configured")
        body = await request.body()
        if not verify_webhook_signature(body, x_ledger_signature, secret):
            raise HTTPException(status_code=401, detail="Invalid signature")
        return {"status": "accepted"}

    return app
