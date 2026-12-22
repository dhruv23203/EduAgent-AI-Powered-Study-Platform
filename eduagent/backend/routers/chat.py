from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from agents import coach_agent
from db.database import get_db
from db.models import ChatMessage, ChatThread, StudyPlan, User, now
from services import documents, search
from services.security import current_user, limit

router = APIRouter(prefix="/api/chat", tags=["chat"])
MAX_FILES = 3


def _thread(thread_id: str, user: User, db: Session) -> ChatThread:
    thread = db.get(ChatThread, thread_id)
    if thread is None or thread.user_id != user.id:
        raise HTTPException(status_code=404, detail="Chat not found.")
    return thread


def _summary(thread: ChatThread) -> dict[str, Any]:
    return {"id": thread.id, "mode": thread.mode, "title": thread.title, "updated_at": thread.updated_at}


def _message(row: ChatMessage) -> dict[str, Any]:
    return {"id": row.id, "role": row.role, "content": row.content, "attachments": row.attachments}


@router.get("/threads")
def list_threads(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    return [_summary(row) for row in db.scalars(select(ChatThread).where(ChatThread.user_id == user.id).order_by(ChatThread.updated_at.desc()).limit(50))]


@router.get("/threads/{thread_id}")
def get_thread(thread_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    thread = _thread(thread_id, user, db)
    messages = db.scalars(select(ChatMessage).where(ChatMessage.thread_id == thread.id).order_by(ChatMessage.id))
    return {**_summary(thread), "messages": [_message(row) for row in messages]}


@router.delete("/threads/{thread_id}", status_code=204)
def delete_thread(thread_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    db.delete(_thread(thread_id, user, db))
    db.commit()


@router.post("/messages")
def send_message(
    message: str = Form("", max_length=8000),
    mode: Literal["academic", "coach"] = Form("academic"),
    thread_id: str = Form(""),
    plan_id: int | None = Form(None),
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    limit(f"chat:{user.id}", 20, 60)
    thread = _thread(thread_id, user, db) if thread_id else None
    mode = thread.mode if thread else mode
    files = [file for file in files if file.filename]
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=422, detail=f"You can attach up to {MAX_FILES} files.")
    question = message.strip() or ("Please explain what is in the attached file." if files else "")
    if not question:
        raise HTTPException(status_code=422, detail="Type a message first.")
    plan = db.get(StudyPlan, plan_id) if plan_id else None
    if plan and plan.user_id != user.id:
        plan = None

    uploads = [documents.read_upload(file) for file in files]
    if coach_agent.in_crisis(question):
        # A fixed, reviewed answer. Never left to a model, a budget, or an outage.
        answer = coach_agent.CRISIS_REPLY
    else:
        history = _history(db, thread)
        context = _context(db, plan, mode, question, uploads)
        db.commit()  # release the connection during the AI call
        answer = coach_agent.reply(user.id, mode, history, question, context, [item.image_url for item in uploads if item.image_url])

    if thread is None:
        thread = ChatThread(user_id=user.id, mode=mode, title=" ".join(question.split())[:70])
        db.add(thread)
        db.flush()
    thread.updated_at = now()
    asked = ChatMessage(thread_id=thread.id, role="user", content=question, attachments=[item.name for item in uploads])
    answered = ChatMessage(thread_id=thread.id, role="assistant", content=answer, attachments=[])
    db.add(asked)
    db.flush()
    db.add(answered)
    db.commit()
    return {"thread": _summary(thread), "messages": [_message(asked), _message(answered)]}


def _history(db: Session, thread: ChatThread | None) -> list[dict[str, str]]:
    if thread is None:
        return []
    rows = db.scalars(select(ChatMessage).where(ChatMessage.thread_id == thread.id).order_by(ChatMessage.id.desc()).limit(8)).all()
    return [{"role": row.role, "content": row.content[:1500]} for row in reversed(rows)]


def _context(db: Session, plan: StudyPlan | None, mode: str, question: str, uploads: list[documents.Document]) -> str:
    parts = []
    if plan:
        parts.append(f"The learner is preparing for {plan.title}. Exam date: {plan.exam_date.isoformat()}. Study time: {plan.daily_hours} hours a day.")
    texts = [f"Attached file {item.name}:\n{item.text[:6000]}" for item in uploads if item.text]
    if mode == "academic" and plan and not uploads:
        passages = search.search(db, plan.id, question, limit=3)
        if passages:
            texts.append(f"From the learner's own material:\n{search.excerpt(passages, 2500)}")
    return "\n\n".join(parts + texts)[:12_000]
