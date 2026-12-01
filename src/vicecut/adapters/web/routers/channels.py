"""Followed channels (streamers) routes."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.mappers import channel_out, channel_state_out
from vicecut.adapters.web.schemas import ChannelIn, ChannelOut, ChannelPatch, ChannelStateOut
from vicecut.application.use_cases.channels import ChannelInput
from vicecut.domain.channels import ChannelCommand

router = APIRouter(tags=["channels"])
Deps = Annotated[WebDeps, Depends(web_deps)]
Statuses = Annotated[list[str] | None, Query(description="Filter by status (repeatable)")]
STATS_WINDOW = timedelta(days=7)


@router.get("/channels")
def list_channels(deps: Deps, status: Statuses = None) -> list[ChannelOut]:
    since = deps.clock.now() - STATS_WINDOW
    return [channel_out(c) for c in deps.queries.channels(tuple(status or ()), since)]


@router.post("/channels", status_code=201)
def add_channel(body: ChannelIn, deps: Deps) -> ChannelStateOut:
    return channel_state_out(deps.channels.add(ChannelInput(body.ref, body.name)))


@router.patch("/channels/{channel_id}")
def update_channel(channel_id: str, body: ChannelPatch, deps: Deps) -> ChannelStateOut:
    return channel_state_out(deps.channels.set_priority(channel_id, body.priority))


@router.post("/channels/{channel_id}:follow")
def follow_channel(channel_id: str, deps: Deps) -> ChannelStateOut:
    return channel_state_out(deps.channels.change_status(channel_id, ChannelCommand.FOLLOW))


@router.post("/channels/{channel_id}:pause")
def pause_channel(channel_id: str, deps: Deps) -> ChannelStateOut:
    return channel_state_out(deps.channels.change_status(channel_id, ChannelCommand.PAUSE))


@router.post("/channels/{channel_id}:ignore")
def ignore_channel(channel_id: str, deps: Deps) -> ChannelStateOut:
    return channel_state_out(deps.channels.change_status(channel_id, ChannelCommand.IGNORE))


@router.post("/channels/{channel_id}:block")
def block_channel(channel_id: str, deps: Deps) -> ChannelStateOut:
    return channel_state_out(deps.channels.change_status(channel_id, ChannelCommand.BLOCK))


@router.delete("/channels/{channel_id}", status_code=204)
def remove_channel(channel_id: str, deps: Deps) -> Response:
    deps.channels.remove(channel_id)
    return Response(status_code=204)
