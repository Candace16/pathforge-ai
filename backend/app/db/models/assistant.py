import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.base import Base

class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    learner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(50), nullable=False) # 'user', 'model', 'system', 'tool'
    content: Mapped[str] = mapped_column(Text, nullable=True) # Text content of the message
    tool_calls: Mapped[list] = mapped_column(JSON, nullable=True) # Optional JSON representation of tool calls
    tool_results: Mapped[list] = mapped_column(JSON, nullable=True) # Optional JSON representation of tool results
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    learner = relationship("Profile", backref="conversation_messages")
