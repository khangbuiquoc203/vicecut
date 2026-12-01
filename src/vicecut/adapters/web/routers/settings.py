"""Settings routes: versioned with ETag / If-Match, plus check and preview tools."""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.errors import PreconditionRequiredError
from vicecut.adapters.web.settings_mappers import (
    ai_check_out,
    history_out,
    schema_out,
    settings_out,
    update_out,
)
from vicecut.adapters.web.settings_schemas import (
    AiCheckOut,
    CaptionPreviewOut,
    DraftIn,
    HistoryEntryOut,
    PresetIn,
    PresetOut,
    SettingsOut,
    SettingsSchemaOut,
    SettingsUpdateOut,
    SettingsValues,
    SystemFactOut,
)
from vicecut.domain.app_settings import PRESETS, SensitivityPreset
from vicecut.domain.errors import DomainError

router = APIRouter(tags=["settings"])
Deps = Annotated[WebDeps, Depends(web_deps)]
IfMatch = Annotated[str | None, Header(description='The ETag from GET /settings, e.g. "3"')]
_ETAG = re.compile(r'^(?:W/)?"?(\d+)"?$')


def expected_version(if_match: str | None) -> int:
    if not if_match:
        raise PreconditionRequiredError("send If-Match with the ETag of the settings you edited")
    found = _ETAG.match(if_match.strip())
    if found is None:
        raise PreconditionRequiredError(f"If-Match must be a settings ETag, got {if_match!r}")
    return int(found.group(1))


def _etag(response: Response, version: int) -> None:
    response.headers["ETag"] = f'"{version}"'


@router.get("/settings")
def get_settings(deps: Deps, response: Response) -> SettingsOut:
    settings = deps.settings.get()
    _etag(response, settings.version)
    return settings_out(settings, deps.settings.ignored_config_paths)


@router.patch("/settings")
def patch_settings(
    body: SettingsValues, deps: Deps, response: Response, if_match: IfMatch = None
) -> SettingsUpdateOut:
    update = deps.settings.update(body, expected_version(if_match))
    _etag(response, update.settings.version)
    return update_out(update, deps.settings.ignored_config_paths)


@router.get("/settings/schema")
def get_schema() -> SettingsSchemaOut:
    return schema_out()


@router.get("/settings/presets")
def list_presets() -> list[PresetOut]:
    return [PresetOut(name=p.value, values=dict(v)) for p, v in PRESETS.items()]


@router.post("/settings:apply-preset")
def apply_preset(
    body: PresetIn, deps: Deps, response: Response, if_match: IfMatch = None
) -> SettingsUpdateOut:
    try:
        preset = SensitivityPreset(body.preset)
    except ValueError:
        raise DomainError(f"unknown preset: {body.preset}") from None
    update = deps.settings.apply_preset(preset, expected_version(if_match))
    _etag(response, update.settings.version)
    return update_out(update, deps.settings.ignored_config_paths)


@router.post("/settings/{section}:reset")
def reset_section(
    section: str, deps: Deps, response: Response, if_match: IfMatch = None
) -> SettingsUpdateOut:
    update = deps.settings.reset_section(section, expected_version(if_match))
    _etag(response, update.settings.version)
    return update_out(update, deps.settings.ignored_config_paths)


@router.get("/settings/history")
def settings_history(
    deps: Deps, limit: Annotated[int, Query(ge=1, le=50)] = 50
) -> list[HistoryEntryOut]:
    return [history_out(e) for e in deps.settings.history(limit)]


@router.post("/settings/history/{entry_id}:revert")
def revert_settings(
    entry_id: int, deps: Deps, response: Response, if_match: IfMatch = None
) -> SettingsUpdateOut:
    update = deps.settings.revert(entry_id, expected_version(if_match))
    _etag(response, update.settings.version)
    return update_out(update, deps.settings.ignored_config_paths)


@router.get("/settings/system")
def system_facts(deps: Deps) -> list[SystemFactOut]:
    return [SystemFactOut(key=k, value=v) for k, v in deps.system_facts]


@router.post("/settings/ai:test")
def test_ai(body: DraftIn, deps: Deps) -> AiCheckOut:
    return ai_check_out(deps.settings_tools.check_ai(body.draft))


@router.post("/settings/notifications:test", status_code=204)
def test_notifications(body: DraftIn, deps: Deps) -> Response:
    deps.settings_tools.send_test_message(body.draft)
    return Response(status_code=204)


@router.post("/settings/publishing:preview-caption")
def preview_caption(body: DraftIn, deps: Deps) -> CaptionPreviewOut:
    return CaptionPreviewOut(caption=deps.settings_tools.preview_caption(body.draft))


@router.post(
    "/settings/render:preview",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
)
def preview_frame(body: DraftIn, deps: Deps) -> Response:
    png = deps.settings_tools.preview_frame(body.draft)
    return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})
