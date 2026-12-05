"""TikTok accounts. Signing in happens outside the browser UI; here we record and verify."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.mappers import account_out
from vicecut.adapters.web.schemas import AccountIn, AccountOut
from vicecut.domain.accounts import AccountMethod

router = APIRouter(tags=["accounts"])
Deps = Annotated[WebDeps, Depends(web_deps)]


@router.get("/accounts")
def list_accounts(deps: Deps) -> list[AccountOut]:
    return [account_out(a) for a in deps.accounts.list()]


@router.post("/accounts", status_code=201)
def add_account(body: AccountIn, deps: Deps) -> AccountOut:
    return account_out(deps.accounts.add(body.name, AccountMethod(body.method)))


@router.post("/accounts/{account_id}:verify")
def verify_account(account_id: str, deps: Deps) -> AccountOut:
    return account_out(deps.accounts.verify(account_id))


@router.delete("/accounts/{account_id}", status_code=204)
def remove_account(account_id: str, deps: Deps) -> Response:
    deps.accounts.remove(account_id)
    return Response(status_code=204)
