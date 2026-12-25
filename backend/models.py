"""Pydantic models for the Real-Time Log Viewer API."""
from typing import List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    log_file: str
    file_size_bytes: int
    tail_offset: int
    subscribers: int
    rotations: int
    watch_active: bool


class TailResponse(BaseModel):
    lines: List[str]
    line_count: int
    offset: int
    file_size: int


class AppendRequest(BaseModel):
    lines: Optional[List[str]] = Field(default=None, max_length=500)
    count: int = Field(default=1, ge=1, le=500)
    message: Optional[str] = Field(default=None, max_length=2_000)


class AppendResponse(BaseModel):
    appended: int
    total_bytes: int


class DemoRequest(BaseModel):
    count: int = Field(default=500, ge=1, le=200_000)
    bytes_per_line: int = Field(default=64, ge=1, le=64 * 1024)


class DemoResponse(BaseModel):
    total_lines: int
    file_size: int
