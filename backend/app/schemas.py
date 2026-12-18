"""The success envelope shared by every endpoint."""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

from app.logs import request_id_var

T = TypeVar("T")


class Meta(BaseModel):
    request_id: str | None = Field(default_factory=request_id_var.get)
    schema_version: Literal["1.0"] = "1.0"


class Envelope(BaseModel, Generic[T]):
    data: T
    meta: Meta = Field(default_factory=Meta)
