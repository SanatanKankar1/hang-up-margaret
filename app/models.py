"""The four tables. One call has many messages and many pieces of evidence.
One message can raise many alerts.
"""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def now():
    return datetime.now(timezone.utc)


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    mode: Mapped[str] = mapped_column(String(10))  # watch or practice
    caller: Mapped[str] = mapped_column(String(30))
    is_scam: Mapped[bool]
    mood: Mapped[str | None] = mapped_column(String(20))
    guardian_on: Mapped[bool]
    outcome: Mapped[str | None] = mapped_column(String(20))  # empty while the call is running
    final_stage: Mapped[int] = mapped_column(default=0)
    visitor: Mapped[str] = mapped_column(String(16), index=True)  # scrambled, never a real address
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    messages: Mapped[list["Message"]] = relationship(order_by="Message.id", cascade="all, delete-orphan")
    evidence: Mapped[list["Evidence"]] = relationship(order_by="Evidence.id", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    speaker: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    trust: Mapped[int]

    alerts: Mapped[list["Alert"]] = relationship(order_by="Alert.id", cascade="all, delete-orphan")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    trick: Mapped[str] = mapped_column(String(200))
    risk: Mapped[int]
    reason: Mapped[str] = mapped_column(Text)
    stopped_call: Mapped[bool]


class Evidence(Base):
    __tablename__ = "evidence"
    # The same phone number is saved only once for each call.
    __table_args__ = (UniqueConstraint("call_id", "kind", "value"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    value: Mapped[str] = mapped_column(String(200))
