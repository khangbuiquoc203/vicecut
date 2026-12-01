"""Secrets routes: write-only. No route ever returns a secret's value."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.settings_mappers import secret_out
from vicecut.adapters.web.settings_schemas import SecretIn, SecretOut
from vicecut.domain.errors import NotFoundError
from vicecut.domain.settings_changes import SecretName

router = APIRouter(tags=["secrets"])
Deps = Annotated[WebDeps, Depends(web_deps)]


def _name(name: str) -> SecretName:
    try:
        return SecretName(name)
    except ValueError:
        raise NotFoundError(f"unknown secret: {name}") from None


@router.get("/secrets")
def list_secrets(deps: Deps) -> list[SecretOut]:
    return [secret_out(s) for s in deps.secrets.statuses()]


@router.put("/secrets/{name}")
def put_secret(name: str, body: SecretIn, deps: Deps) -> SecretOut:
    return secret_out(deps.secrets.put(_name(name), body.value))


@router.delete("/secrets/{name}", status_code=204)
def delete_secret(name: str, deps: Deps) -> Response:
    deps.secrets.delete(_name(name))
    return Response(status_code=204)
