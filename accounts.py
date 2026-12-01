from itertools import count

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/accounts", tags=["accounts"])


class AccountCreate(BaseModel):
    name: str
    type: str = "checking"
    balance: float = 0.0


class AccountUpdate(BaseModel):
    name: str | None = None
    type: str | None = None
    balance: float | None = None


class Account(AccountCreate):
    id: int


# In-memory storage; data is lost when the server restarts.
_accounts: dict[int, Account] = {}
_next_id = count(1)


def _get_or_404(account_id: int) -> Account:
    account = _accounts.get(account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.get("", response_model=list[Account])
def list_accounts():
    return list(_accounts.values())


@router.post("", response_model=Account, status_code=201)
def create_account(data: AccountCreate):
    account = Account(id=next(_next_id), **data.model_dump())
    _accounts[account.id] = account
    return account


@router.get("/{account_id}", response_model=Account)
def get_account(account_id: int):
    return _get_or_404(account_id)


@router.patch("/{account_id}", response_model=Account)
def update_account(account_id: int, data: AccountUpdate):
    account = _get_or_404(account_id)
    updated = account.model_copy(update=data.model_dump(exclude_unset=True))
    _accounts[account_id] = updated
    return updated


@router.delete("/{account_id}", status_code=204)
def delete_account(account_id: int):
    _get_or_404(account_id)
    del _accounts[account_id]
