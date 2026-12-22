import csv
import io
from datetime import date, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from agents import plan_agent
from db.database import get_db
from db.models import QuizQuestion, StudyPlan, TaskCompletion, User
from routers.deps import owned_plan
from services import documents, progress, search
from services.clock import today
from services.security import current_user, limit

router = APIRouter(prefix="/api/plans", tags=["plans"])


def summary(plan: StudyPlan) -> dict[str, Any]:
    return {
        "id": plan.id,
        "title": plan.title,
        "start_date": plan.start_date,
        "exam_date": plan.exam_date,
        "daily_hours": plan.daily_hours,
        "days_left": max(0, (plan.exam_date - today()).days),
        "status": "completed" if plan.exam_date < today() else "active",
        "topics": [topic["name"] for topic in plan.topics],
    }


def day_for(plan: StudyPlan, wanted: date) -> dict[str, Any]:
    """The plan's day for a date; the last study day once the plan has run out."""
    return next((day for day in plan.days if day["date"] == wanted.isoformat()), plan.days[-1])


@router.get("")
def list_plans(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    plans = db.scalars(select(StudyPlan).where(StudyPlan.user_id == user.id).options(defer(StudyPlan.days)).order_by(StudyPlan.created_at.desc()))
    return [summary(plan) for plan in plans]


@router.post("", status_code=201)
def create_plan(
    exam_date: date = Form(...),
    daily_hours: int = Form(..., ge=1, le=12),
    subject: str = Form("", max_length=80),
    topics_text: str = Form("", max_length=50_000),
    syllabus: UploadFile | None = File(None),
    notes: UploadFile | None = File(None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    limit(f"plan:{user.id}", 20, 3600)
    if exam_date <= today():
        raise HTTPException(status_code=422, detail="The exam date must be after today.")
    if (exam_date - today()).days > 365:
        raise HTTPException(status_code=422, detail="Plans can run for up to one year. Please pick an earlier date.")
    subject = subject.strip()
    db.commit()  # release the connection while files are read and the AI works
    syllabus_text = "\n".join(filter(None, [documents.clean(topics_text), documents.study_text(user.id, syllabus) if syllabus and syllabus.filename else ""]))
    notes_text = documents.study_text(user.id, notes) if notes and notes.filename else ""
    if not (subject or syllabus_text or notes_text):
        raise HTTPException(status_code=422, detail="Add a course name, a syllabus, or a list of topics.")
    title, topics, warning = plan_agent.read_syllabus(user.id, subject, syllabus_text, notes_text)
    if not topics:
        raise HTTPException(status_code=422, detail="No topics were found. Paste your topics, one per line, and try again.")
    plan = StudyPlan(
        user_id=user.id,
        title=title,
        exam_date=exam_date,
        start_date=today(),
        daily_hours=daily_hours,
        topics=topics,
        days=plan_agent.build_schedule(topics, today(), exam_date, daily_hours),
    )
    db.add(plan)
    db.flush()
    search.index(db, user.id, plan.id, "syllabus", syllabus_text)
    search.index(db, user.id, plan.id, "notes", notes_text)
    db.commit()
    return {**summary(plan), "warning": warning}


@router.get("/{plan_id}")
def get_plan(plan: StudyPlan = Depends(owned_plan)) -> dict:
    return {**summary(plan), "topic_details": plan.topics, "days": plan.days}


@router.delete("/{plan_id}", status_code=204)
def delete_plan(plan: StudyPlan = Depends(owned_plan), db: Session = Depends(get_db)) -> None:
    db.delete(plan)
    db.commit()


@router.post("/{plan_id}/reschedule")
def reschedule(plan: StudyPlan = Depends(owned_plan), db: Session = Depends(get_db)) -> dict:
    """Missed some days? Spread what is left over the time that remains."""
    start = today()
    if plan.exam_date <= start:
        raise HTTPException(status_code=422, detail="This plan's exam date has passed.")
    studied = {
        day.isoformat() for day in db.scalars(select(TaskCompletion.task_date).where(TaskCompletion.plan_id == plan.id, TaskCompletion.task_type == "concepts"))
    }
    done = {tuple(unit) for day in plan.days if day["date"] in studied for session in day["sessions"] for unit in session.get("units", [])}
    past = [day for day in plan.days if day["date"] < start.isoformat() or (day["date"] == start.isoformat() and day["date"] in studied)]
    begin = start + timedelta(days=1) if past and past[-1]["date"] == start.isoformat() else start
    if begin < plan.exam_date:
        plan.days = past + plan_agent.build_schedule(plan.topics, begin, plan.exam_date, plan.daily_hours, done, first_day=len(past) + 1)
        db.commit()
    return get_plan(plan)


class TaskUpdate(BaseModel):
    task: Literal["concepts", "practice"]
    done: bool


@router.get("/{plan_id}/today")
def get_today(plan: StudyPlan = Depends(owned_plan), db: Session = Depends(get_db)) -> dict:
    data = progress.activity(db, plan.id)
    now = today()
    day = day_for(plan, now)
    studied = data["tasks"].keys()
    missed = [row for row in plan.days if row["date"] < now.isoformat() and date.fromisoformat(row["date"]) not in studied]
    return {
        "date": now,
        "day": day,
        "concepts": "concepts" in data["tasks"][now],
        "practice": "practice" in data["tasks"][now],
        "quizzes": data["quizzes"][now],
        "quizzes_needed": progress.QUIZZES_PER_DAY,
        "complete": now in data["complete"],
        "streak": progress.streak(data),
        "missed_days": len(missed) if plan.exam_date > now else 0,
        "days_done": len({date.fromisoformat(row["date"]) for row in plan.days} & studied),
        "total_days": len(plan.days),
    }


@router.put("/{plan_id}/today")
def update_today(payload: TaskUpdate, plan: StudyPlan = Depends(owned_plan), db: Session = Depends(get_db)) -> dict:
    row = {"plan_id": plan.id, "task_date": today(), "task_type": payload.task}
    if payload.done:
        db.add(TaskCompletion(**row))
        try:
            db.commit()
        except IntegrityError:  # already ticked, for example on another device
            db.rollback()
            db.refresh(plan)
    else:
        db.execute(delete(TaskCompletion).filter_by(**row))
        db.commit()
    return get_today(plan, db)


def _download(body: str, filename: str, media_type: str) -> Response:
    return Response(body, media_type=media_type, headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/{plan_id}/export/plan.txt")
def export_plan(plan: StudyPlan = Depends(owned_plan)) -> Response:
    lines = [plan.title, f"Exam: {plan.exam_date.isoformat()}", ""]
    for day in plan.days:
        lines.append(f"Day {day['day']} - {day['date']}")
        for session in day["sessions"]:
            lines.append(f"  {session['topic']}: {session['subtopic']} ({session['hours']}h)")
            lines.append(f"    {session['activity']}")
            lines += [f"    - {point}" for point in session["focus"]]
        lines.append("")
    return _download("\n".join(lines), "study-plan.txt", "text/plain; charset=utf-8")


def _cell(value: str) -> str:
    """Stop spreadsheet apps from running text as a formula."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


@router.get("/{plan_id}/export/flashcards.csv")
def export_flashcards(plan: StudyPlan = Depends(owned_plan), db: Session = Depends(get_db)) -> Response:
    """Real question-and-answer cards from the learner's own quizzes, ready for Anki."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Topic", "Question", "Answer"])
    for question in db.scalars(select(QuizQuestion).where(QuizQuestion.plan_id == plan.id, QuizQuestion.served).order_by(QuizQuestion.created_at)):
        writer.writerow([_cell(question.topic), _cell(question.question), _cell(f"{question.options[question.correct_answer]}. {question.explanation}")])
    return _download("\ufeff" + output.getvalue(), "flashcards.csv", "text/csv; charset=utf-8")
