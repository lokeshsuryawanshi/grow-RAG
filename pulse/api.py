"""HTTP routes for the Weekly Pulse page. The page reads the last pipeline run and drives the approval gate."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pulse import actions, pipeline

router = APIRouter(prefix="/api/pulse")


class Decision(BaseModel):
    digest: str = Field(max_length=100)
    approve: bool
    approver_key: str | None = Field(default=None, max_length=200)


def _latest() -> dict:
    try:
        return pipeline.latest()
    except FileNotFoundError:
        raise HTTPException(404, "No pulse has been generated yet. Run: python scripts/run_pulse.py")


@router.get("/latest")
def latest() -> dict:
    return _latest()


@router.get("/prepare")
def prepare() -> dict:
    """What would be saved and drafted. Nothing happens until /decision approves it."""
    return actions.prepare(_latest())


@router.post("/decision")
async def decision(d: Decision) -> dict:
    result = _latest()
    if not d.approve:
        return actions.reject(result, d.digest)
    try:
        return await actions.approve(result, d.digest, d.approver_key)
    except ValueError as e:
        raise HTTPException(409, str(e))
    except PermissionError as e:
        raise HTTPException(403, str(e))
