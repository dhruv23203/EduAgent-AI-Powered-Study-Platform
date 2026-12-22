from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agents import llm, quiz_agent
from db.database import get_db
from db.models import QuizAnswer, QuizQuestion, QuizRun, ReviewCard, StudyPlan, User, now
from routers.deps import owned_plan
from routers.plans import day_for
from services import cache, progress, search
from services.clock import local_date, today
from services.security import current_user, limit

router = APIRouter(prefix="/api", tags=["quizzes"])
QUIZ_SIZE = 5
MIN_QUIZ_SIZE = 3
REVISION_SIZE = 10


class StartQuiz(BaseModel):
    kind: Literal["daily", "revision"] = "daily"
    topic: str = Field(default="", max_length=120)
    difficulty: Literal["Auto", "Easy", "Medium", "Hard"] = "Auto"


class Answer(BaseModel):
    question_id: str = Field(max_length=32)
    selected: Literal["A", "B", "C", "D"]


def view(db: Session, run: QuizRun) -> dict[str, Any]:
    """The correct answer is included only for questions already answered."""
    rows = db.execute(
        select(QuizAnswer, QuizQuestion).join(QuizQuestion, QuizQuestion.id == QuizAnswer.question_id).where(QuizAnswer.run_id == run.id).order_by(QuizAnswer.position)
    ).all()
    questions = []
    for answer, question in rows:
        item = {
            "id": question.id,
            "topic": question.topic,
            "subtopic": question.subtopic,
            "difficulty": question.difficulty,
            "question": question.question,
            "options": question.options,
            "selected": answer.selected,
        }
        if answer.selected:
            item |= {"correct_answer": question.correct_answer, "explanation": question.explanation}
        questions.append(item)
    return {
        "id": run.id,
        "plan_id": run.plan_id,
        "kind": run.kind,
        "topic": run.topic,
        "subtopic": run.subtopic,
        "questions": questions,
        "result": {"score": run.score, "correct": run.correct, "total": run.total, "coins_earned": run.coins_earned} if run.finished_at else None,
    }


def _create_run(db: Session, user: User, plan: StudyPlan, kind: str, topic: str, subtopic: str, questions: list[QuizQuestion]) -> QuizRun:
    run = QuizRun(user_id=user.id, plan_id=plan.id, kind=kind, topic=topic[:120], subtopic=subtopic[:240], total=len(questions))
    db.add(run)
    db.flush()
    for position, question in enumerate(questions):
        question.served = True
        db.add(QuizAnswer(run_id=run.id, question_id=question.id, plan_id=plan.id, position=position))
    db.commit()
    return run


def _pick_topic(db: Session, plan: StudyPlan, wanted: str) -> tuple[str, str]:
    if wanted:
        if wanted not in {topic["name"] for topic in plan.topics}:
            raise HTTPException(status_code=422, detail="That topic is not in this plan.")
        return wanted, ""
    sessions = day_for(plan, today())["sessions"]
    session = sessions[progress.quizzes_today(db, plan.id) % len(sessions)]
    return session["topic"], session["subtopic"] if session["kind"] == "learn" else ""


def _pick_difficulty(db: Session, plan: StudyPlan, topic: str) -> str:
    """Follow the learner: harder after consistent success, easier after repeated misses."""
    recent = db.scalars(
        select(QuizAnswer.is_correct)
        .join(QuizQuestion, QuizQuestion.id == QuizAnswer.question_id)
        .where(QuizAnswer.plan_id == plan.id, QuizQuestion.topic == topic, QuizAnswer.answered_at.is_not(None))
        .order_by(QuizAnswer.answered_at.desc())
        .limit(10)
    ).all()
    if len(recent) < 5:
        return "Medium"
    share = sum(recent) / len(recent)
    return "Hard" if share >= 0.85 else "Easy" if share < 0.5 else "Medium"


def _daily_questions(db: Session, user: User, plan: StudyPlan, topic: str, subtopic: str, difficulty: str) -> list[QuizQuestion]:
    scope = [QuizQuestion.plan_id == plan.id, QuizQuestion.topic == topic, QuizQuestion.subtopic == subtopic]
    pool = select(QuizQuestion).where(*scope, QuizQuestion.difficulty == difficulty, QuizQuestion.served.is_(False)).order_by(QuizQuestion.created_at).limit(QUIZ_SIZE)
    ready = list(db.scalars(pool))
    if len(ready) >= QUIZ_SIZE:
        return ready
    earlier = list(db.scalars(select(QuizQuestion.question).where(QuizQuestion.plan_id == plan.id, QuizQuestion.topic == topic).order_by(QuizQuestion.created_at.desc()).limit(60)))
    material = search.excerpt(search.search(db, plan.id, f"{topic} {subtopic}"))
    db.commit()  # do not hold a database connection during the AI calls

    failure: llm.AIError | None = None
    fresh: list[dict[str, Any]] = []
    for _ in range(2):
        try:
            fresh += quiz_agent.generate(user.id, plan.title, topic, subtopic, difficulty, material, earlier + [row["question"] for row in fresh])
        except llm.AIError as exc:
            failure = exc
            if exc.code != "bad_output":
                break
        if len(ready) + len(fresh) >= MIN_QUIZ_SIZE:
            break
    if len(ready) + len(fresh) < MIN_QUIZ_SIZE:
        fresh += quiz_agent.from_bank(topic, subtopic, earlier)
    if len(ready) + len(fresh) < MIN_QUIZ_SIZE:
        raise failure or llm.AIError("bad_output")
    rows = [QuizQuestion(user_id=user.id, plan_id=plan.id, topic=topic, subtopic=subtopic, difficulty=difficulty, **item) for item in fresh]
    db.add_all(rows)
    db.flush()
    return (ready + rows)[:QUIZ_SIZE]


@router.post("/plans/{plan_id}/quizzes")
def start_quiz(payload: StartQuiz, plan: StudyPlan = Depends(owned_plan), user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    limit(f"quiz:{user.id}", 20, 600)
    with cache.lock(f"quiz:{plan.id}", ttl=240) as held:
        if not held:
            raise HTTPException(status_code=409, detail="Your quiz is already being prepared. Please wait a few seconds.")
        # A reload or a second device continues the open quiz instead of paying for a new one.
        unfinished = select(QuizRun).where(
            QuizRun.plan_id == plan.id, QuizRun.kind == payload.kind, QuizRun.finished_at.is_(None), QuizRun.created_at > now() - timedelta(hours=24)
        )
        if payload.topic:
            unfinished = unfinished.where(QuizRun.topic == payload.topic)
        run = db.scalar(unfinished.order_by(QuizRun.created_at.desc()).limit(1))
        if run:
            return view(db, run)
        if payload.kind == "revision":
            due = db.scalars(
                select(QuizQuestion)
                .join(ReviewCard, ReviewCard.question_id == QuizQuestion.id)
                .where(ReviewCard.plan_id == plan.id, ReviewCard.due_on <= today())
                .order_by(ReviewCard.due_on, ReviewCard.misses.desc())
                .limit(REVISION_SIZE)
            ).all()
            if not due:
                raise HTTPException(status_code=404, detail="Nothing is due for revision right now.")
            return view(db, _create_run(db, user, plan, "revision", "Revision", "", list(due)))
        topic, subtopic = _pick_topic(db, plan, payload.topic)
        difficulty = _pick_difficulty(db, plan, topic) if payload.difficulty == "Auto" else payload.difficulty
        questions = _daily_questions(db, user, plan, topic, subtopic, difficulty)
        return view(db, _create_run(db, user, plan, "daily", topic, subtopic, questions))


def owned_run(run_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> QuizRun:
    # The row lock keeps two quick taps, or two devices, from finishing the same quiz twice.
    run = db.scalar(select(QuizRun).where(QuizRun.id == run_id, QuizRun.user_id == user.id).with_for_update())
    if run is None:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return run


@router.get("/quizzes/{run_id}")
def get_quiz(run: QuizRun = Depends(owned_run), db: Session = Depends(get_db)) -> dict:
    return view(db, run)


@router.post("/quizzes/{run_id}/answers")
def answer_question(payload: Answer, run: QuizRun = Depends(owned_run), user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    """The first answer counts. The last one finishes the quiz and pays the coins."""
    row = db.scalar(select(QuizAnswer).where(QuizAnswer.run_id == run.id, QuizAnswer.question_id == payload.question_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    if row.selected is None:
        question = db.get(QuizQuestion, row.question_id)
        row.selected = payload.selected
        row.is_correct = question.correct_answer == payload.selected
        row.answered_at = now()
        progress.schedule_review(db, run.plan_id, question.id, row.is_correct)
        db.flush()
        left = db.scalar(select(func.count()).select_from(QuizAnswer).where(QuizAnswer.run_id == run.id, QuizAnswer.selected.is_(None)))
        if left == 0:
            db.refresh(user, with_for_update=True)
            progress.finish_run(db, run, user)
        db.commit()
    return view(db, run)


@router.get("/plans/{plan_id}/revision")
def revision(plan: StudyPlan = Depends(owned_plan), db: Session = Depends(get_db)) -> dict:
    cards = db.execute(select(ReviewCard.due_on, QuizQuestion.topic).join(QuizQuestion, QuizQuestion.id == ReviewCard.question_id).where(ReviewCard.plan_id == plan.id)).all()
    topics: dict[str, int] = {}
    upcoming: dict[str, int] = {}
    for due_on, topic in cards:
        if due_on and due_on <= today():
            topics[topic] = topics.get(topic, 0) + 1
        elif due_on:
            upcoming[due_on.isoformat()] = upcoming.get(due_on.isoformat(), 0) + 1
    runs = db.scalars(
        select(QuizRun).where(QuizRun.plan_id == plan.id, QuizRun.kind == "revision", QuizRun.finished_at.is_not(None)).order_by(QuizRun.finished_at.desc()).limit(10)
    )
    return {
        "due": sum(topics.values()),
        "topics": [{"topic": topic, "count": count} for topic, count in sorted(topics.items(), key=lambda row: -row[1])],
        "upcoming": [{"date": day, "count": upcoming[day]} for day in sorted(upcoming)][:7],
        "mastered": sum(1 for due_on, _ in cards if due_on is None),
        "history": [{"id": run.id, "date": local_date(run.finished_at), "score": run.score, "correct": run.correct, "total": run.total} for run in runs],
        "mistakes": progress.recent_mistakes(db, plan.id, 12),
    }
