from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.tools.copilot_agent import (
    chat_with_copilot,
    get_conversation_detail,
    list_user_conversations,
)
from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.models.user import User
from app.schemas.copilot import (
    ConversationDetailResponse,
    ConversationResponse,
    CopilotChatRequest,
    CopilotChatResponse,
)

router = APIRouter(
    prefix="/copilot",
    tags=["AI Maintenance Copilot"],
    dependencies=[Depends(rate_limit_dependency)],
)


@router.post("/chat", response_model=CopilotChatResponse)
def copilot_chat(
    payload: CopilotChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return chat_with_copilot(
        db=db,
        user=current_user,
        message=payload.message,
        conversation_id=payload.conversation_id,
        factory_id=payload.factory_id,
        machine_id=payload.machine_id,
    )


@router.get("/conversations", response_model=list[ConversationResponse])
def get_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_user_conversations(db, current_user)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_conversation_detail(db, conversation_id, current_user)
