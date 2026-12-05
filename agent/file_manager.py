from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from send2trash import send2trash

router = APIRouter(prefix="/api/files", tags=["files"])
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
THIS_PC = "This PC"


def available_drives() -> list[dict]:
    """Return mounted Windows drive roots, like the This PC view in Explorer."""
    if os.name != "nt":
        return [{
            "name": Path("/").anchor or "/",
            "path": str(Path("/")),
            "is_dir": True,
            "size": None,
            "modified": None,
        }]

    mask = ctypes.windll.kernel32.GetLogicalDrives()
    drives = []
    for index in range(26):
        if mask & (1 << index):
            letter = chr(ord("A") + index)
            drive = Path(f"{letter}:\\")
            drives.append({
                "name": f"{letter}:",
                "path": str(drive),
                "is_dir": True,
                "size": None,
                "modified": None,
            })
    return drives


def safe_path(raw: str | None) -> Path:
    """Resolve a user-selected path; Windows ACLs remain the final permission boundary."""
    candidate = Path(raw).expanduser() if raw else Path.home()
    if not candidate.is_absolute():
        candidate = Path.home() / candidate
    try:
        return candidate.resolve(strict=False)
    except (OSError, RuntimeError):
        raise HTTPException(status_code=400, detail="That path could not be resolved")


class RenameRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2000)
    new_name: str = Field(min_length=1, max_length=255)


class DeleteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2000)


@router.get("")
def list_files(path: str | None = None):
    if not path or path.strip().lower() in {"this pc", "computer"}:
        return {"current": THIS_PC, "parent": None, "root": THIS_PC, "items": available_drives()}

    folder = safe_path(path)
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=404, detail="Folder not found or drive is unavailable")

    entries = []
    try:
        children = sorted(folder.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
        for item in children[:1000]:
            try:
                stat = item.stat()
                entries.append({
                    "name": item.name,
                    "path": str(item),
                    "is_dir": item.is_dir(),
                    "size": stat.st_size if item.is_file() else None,
                    "modified": stat.st_mtime,
                })
            except (OSError, PermissionError):
                # Explorer skips entries the current Windows account cannot inspect.
                continue
    except PermissionError:
        raise HTTPException(status_code=403, detail="Windows denied access to this folder")

    parent = str(folder.parent) if folder.parent != folder else THIS_PC
    return {"current": str(folder), "parent": parent, "root": THIS_PC, "items": entries}


@router.get("/download")
def download_file(path: str):
    target = safe_path(path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(target, filename=target.name)


@router.post("/upload")
async def upload_file(path: Annotated[str, Form()], file: Annotated[UploadFile, File()]):
    folder = safe_path(path)
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=404, detail="Destination folder not found")
    filename = Path(file.filename or "upload").name
    if filename in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid filename")
    destination = folder / filename
    if destination.exists():
        raise HTTPException(status_code=409, detail="A file with that name already exists")
    temp_path = destination.with_name(destination.name + ".control-upload")
    written = 0
    try:
        with temp_path.open("xb") as output:
            while chunk := await file.read(1024 * 1024):
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Uploads are limited to 100 MB")
                output.write(chunk)
        temp_path.replace(destination)
    except HTTPException:
        temp_path.unlink(missing_ok=True)
        raise
    except OSError:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Could not save the uploaded file")
    finally:
        await file.close()
    return {"ok": True, "name": filename, "size": written}


@router.post("/rename")
def rename_file(request: RenameRequest):
    source = safe_path(request.path)
    if not source.exists():
        raise HTTPException(status_code=404, detail="Item not found")
    name = Path(request.new_name).name
    if name != request.new_name or name in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Enter a valid name without folder separators")
    if source.parent == source:
        raise HTTPException(status_code=403, detail="A drive root cannot be renamed")
    destination = source.with_name(name)
    if destination.exists():
        raise HTTPException(status_code=409, detail="An item with that name already exists")
    try:
        source.rename(destination)
    except OSError:
        raise HTTPException(status_code=400, detail="Windows could not rename this item")
    return {"ok": True, "path": str(destination)}


@router.post("/delete")
def delete_file(request: DeleteRequest):
    target = safe_path(request.path)
    if target.parent == target:
        raise HTTPException(status_code=403, detail="A drive root cannot be deleted")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Item not found")
    try:
        # Send items to the Windows Recycle Bin so they can be restored.
        send2trash(str(target))
    except OSError:
        raise HTTPException(status_code=400, detail="Windows could not move this item to the Recycle Bin")
    return {"ok": True, "recycled": True}
