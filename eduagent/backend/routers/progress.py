from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agents import coach_agent, llm
from db.database import get_db
from db.models import QuizAnswer, QuizRun, StreakRecovery, StudyPlan, User
from routers.deps import owned_plan
from services import cache, progress
from services.clock import local_date, today
from services.security import current_user

router = APIRouter(prefix="/api/plans/{plan_id}", tags=["progress"])


@router.get("/progress")
def get_progress(plan: StudyPlan = Depends(owned_plan), user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    data = progress.activity(db, plan.id)
    topics = progress.accuracy_by_topic(db, plan.id)
    total, correct = sum(row["total"] for row in topics), sum(row["correct"] for row in topics)
    practised = {row["topic"] for row in topics}
    heatmap = []
    day = plan.start_date
    while day <= min(today(), plan.exam_date):
        heatmap.append(
            {
                "date": day,
                "steps": len(data["tasks"][day]) + min(data["quizzes"][day], progress.QUIZZES_PER_DAY),
                "complete": day in data["complete"],
                "recovered": day in data["recovered"],
            }
        )
        day += timedelta(days=1)
    runs = db.scalars(select(QuizRun).where(QuizRun.plan_id == plan.id, QuizRun.finished_at.is_not(None)).order_by(QuizRun.finished_at.desc()).limit(20))
    return {
        "accuracy": round(100 * correct / total, 1) if total else None,
        "questions": total,
        "streak": progress.streak(data),
        "coins": user.coins,
        "topics": topics,
        "not_started": [topic["name"] for topic in plan.topics if topic["name"] not in practised],
        "heatmap": heatmap,
        "badges": progress.badges(db, plan.id, data),
        "recent": [
            {"id": run.id, "kind": run.kind, "topic": run.topic, "score": run.score, "correct": run.correct, "total": run.total, "date": local_date(run.finished_at)}
            for run in runs
        ],
        "recovery": {"cost": progress.RECOVERY_COST, "available": _can_recover(data) and user.coins >= progress.RECOVERY_COST},
    }


@router.get("/advice")
def get_advice(plan: StudyPlan = Depends(owned_plan), user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    """AI feedback, recomputed only after a new quiz is finished."""
    accuracy = progress.accuracy_by_topic(db, plan.id)
    latest = db.scalar(select(func.max(QuizAnswer.id)).join(QuizRun).where(QuizAnswer.plan_id == plan.id, QuizRun.finished_at.is_not(None)))
    if not latest:
        return coach_agent.basic_advice([])
    key = f"advice:{plan.id}:{latest}"
    if saved := cache.get(key):
        return saved
    mistakes = progress.recent_mistakes(db, plan.id)
    db.commit()
    try:
        result = coach_agent.advice(user.id, accuracy, mistakes)
        cache.put(key, result, 7 * 86400)
    except (llm.AIError, KeyError, TypeError):
        result = coach_agent.basic_advice(accuracy)
        cache.put(key, result, 600)
    return result


def _can_recover(data: dict) -> bool:
    """Only yesterday, and only when there was a streak to save."""
    yesterday = today() - timedelta(days=1)
    active = data["complete"] | data["recovered"]
    return yesterday not in active and yesterday - timedelta(days=1) in active


@router.post("/recover-streak")
def recover_streak(plan: StudyPlan = Depends(owned_plan), user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not _can_recover(progress.activity(db, plan.id)):
        raise HTTPException(status_code=400, detail="There is no missed day to recover. You can recover yesterday if you had a streak before it.")
    db.refresh(user, with_for_update=True)
    if user.coins < progress.RECOVERY_COST:
        raise HTTPException(status_code=400, detail=f"You need {progress.RECOVERY_COST} coins to recover a day.")
    user.coins -= progress.RECOVERY_COST
    db.add(StreakRecovery(plan_id=plan.id, recovered_date=today() - timedelta(days=1)))
    try:
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(status_code=400, detail="That day is already recovered.") from exc
    return get_progress(plan, user, db)
