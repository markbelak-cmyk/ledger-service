from pydantic import BaseModel, Field


class AccountCreate(BaseModel):
    id: str
    name: str
    balance_cents: int = Field(default=0, ge=0)
    currency: str = "USD"


class AccountResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    balance_cents: int
    currency: str


class OrderCreate(BaseModel):
    id: str
    account_id: str
    amount_cents: int = Field(gt=0)


class OrderResponse(BaseModel):
    id: str
    tenant_id: str
    account_id: str
    amount_cents: int
    status: str


class TransferRequest(BaseModel):
    from_account_id: str
    to_account_id: str
    amount_cents: int = Field(gt=0)


class RefundRequest(BaseModel):
    id: str
    amount_cents: int = Field(gt=0)
