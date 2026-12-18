from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CopilotChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: int | None = None
    factory_id: int | None = None
    machine_id: int | None = None


class ConversationMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | None = None
    citations: list[dict[str, Any]] | None = None
    created_at: datetime


class CopilotChatResponse(BaseModel):
    conversation_id: int
    user_message: ConversationMessageResponse
    assistant_message: ConversationMessageResponse
    tools_used: list[str] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    factory_id: int | None = None
    machine_id: int | None = None
    title: str
    created_at: datetime
    updated_at: datetime | None = None


class ConversationDetailResponse(ConversationResponse):
    messages: list[ConversationMessageResponse] = Field(default_factory=list)
