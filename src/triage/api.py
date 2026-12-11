from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .service import TriageService

app = FastAPI(title="Complaint Triage Agent", version="0.1.0")
service = TriageService()
STATIC = Path(__file__).resolve().parent / "static"


class NewComplaint(BaseModel):
    text: str = Field(min_length=10, max_length=8000)


class Decision(BaseModel):
    approved: bool
    edited_draft: str = ""
    note: str = ""


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": service.s.llm_mode}


@app.post("/complaints")
async def create(c: NewComplaint) -> dict:
    return await service.start(c.text)


@app.get("/complaints/{cid}")
async def read(cid: str) -> dict:
    out = await service.get(cid)
    if out is None:
        raise HTTPException(404, "not found")
    return out


@app.post("/complaints/{cid}/decision")
async def decide(cid: str, d: Decision) -> dict:
    current = await service.get(cid)
    if current is None:
        raise HTTPException(404, "not found")
    if current["status"] != "awaiting_approval":
        raise HTTPException(409, f"complaint is {current['status']}")
    return await service.decide(cid, d.approved, d.edited_draft, d.note)
