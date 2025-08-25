from dataclasses import dataclass
from typing import Optional


@dataclass
class ConversationCreateSchema:
    title: Optional[str] = None


@dataclass
class MessageGenerateSchema:
    message_content: str
    conversation_id: Optional[int] = None


@dataclass
class MessageRateSchema:
    rating: str  # 1-5
    comment: Optional[str]
