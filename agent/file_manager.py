from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/files", tags=["files"])
ROOT_DIR = Path.home().resolve()
MAX_UPLOAD_BYTES = 100 * 1024 * 1024


def safe_path(raw: str | None) -> Path:
    candidate = Path(raw).expanduser() if raw else ROOT_DIR
    if not candidate.is_absolute():
        candidate = ROOT_DIR / candidate
    try:
        resolved = candidate.resolve(strict=False)
        resolved.relative_to(ROOT_DIR)
    except (OSError, ValueError):
        raise HTTPException(status_code=403, detail="Access is limited to your Windows user folder")
    return resolved


class RenameRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2000)
    new_name: str = Field(min_length=1, max_length=255)


class DeleteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2000)


@router.get("")
def list_files(path: str | None = None):
    folder = safe_path(path)
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=404, detail="Folder not found")
    entries = []
    try:
        children = sorted(folder.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
        for item in children[:500]:
            try:
                resolved = item.resolve(strict=False)
                resolved.relative_to(ROOT_DIR)
                stat = item.stat()
                entries.append({
                    "name": item.name,
                    "path": str(item),
                    "is_dir": item.is_dir(),
                    "size": stat.st_size if item.is_file() else None,
                    "modified": stat.st_mtime,
                })
            except (OSError, ValueError):
                continue
    except PermissionError:
        raise HTTPException(status_code=403, detail="Windows denied access to this folder")
    return {"current": str(folder), "parent": str(folder.parent) if folder != ROOT_DIR else None,
            "root": str(ROOT_DIR), "items": entries}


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
    destination = safe_path(str(folder / filename))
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
    destination = safe_path(str(source.with_name(name)))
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
    if target == ROOT_DIR:
        raise HTTPException(status_code=403, detail="The user folder itself cannot be deleted")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Item not found")
    try:
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    except OSError:
        raise HTTPException(status_code=400, detail="Windows could not delete this item")
    return {"ok": True}
