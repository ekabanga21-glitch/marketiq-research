"""Base document model: maps Mongo `_id` (ObjectId) to a string `id`."""
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from bson import ObjectId
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

PyObjectId = Annotated[str, BeforeValidator(lambda v: str(v) if isinstance(v, ObjectId) else v)]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    # Mongo returns naive datetimes that are already UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class BaseDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: Optional[PyObjectId] = Field(default=None, alias="_id")

    @classmethod
    def from_mongo(cls, doc: dict[str, Any] | None):
        if doc is None:
            return None
        model = cls.model_validate(doc)
        for name, value in model.__dict__.items():
            if isinstance(value, datetime):
                setattr(model, name, as_utc(value))
        return model

    def to_mongo(self) -> dict[str, Any]:
        data = self.model_dump(by_alias=True, exclude_none=False)
        data.pop("_id", None)
        if self.id:
            data["_id"] = ObjectId(self.id)
        return data
