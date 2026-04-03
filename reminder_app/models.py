from dataclasses import dataclass
from datetime import datetime


@dataclass
class Reminder:
    id: int | None
    title: str
    notes: str
    due_at: datetime
    channels: list[str]
    email_to: str | None = None
    phone_to: str | None = None
    status: str = "queued"
    created_at: datetime | None = None
    updated_at: datetime | None = None
    sent_at: datetime | None = None
    last_error: str | None = None


def format_channels(channels: list[str]) -> str:
    return ",".join(sorted({channel.strip() for channel in channels if channel.strip()}))


def parse_channels(raw: str) -> list[str]:
    return [channel.strip() for channel in raw.split(",") if channel.strip()]
