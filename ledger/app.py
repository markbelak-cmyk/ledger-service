from fastapi import Depends, FastAPI, HTTPException

from ledger.auth import RequestContext, get_request_context
from ledger.db import get_connection, init_db
from ledger.models import AccountCreate, AccountResponse, OrderCreate, OrderResponse


def create_app(db_path: str = ":memory:") -> FastAPI:
    app = FastAPI(title="Ledger Service")
    conn = get_connection(db_path)
    init_db(conn)
    app.state.db = conn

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
        return OrderResponse(
            id=payload.id,
            tenant_id=ctx.tenant_id,
            account_id=payload.account_id,
            amount_cents=payload.amount_cents,
            status="paid",
        )

    return app
