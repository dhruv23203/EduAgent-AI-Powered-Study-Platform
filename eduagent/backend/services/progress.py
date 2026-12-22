"""Streaks, coins, badges and spaced repetition."""

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db.models import QuizAnswer, QuizQuestion, QuizRun, ReviewCard, StreakRecovery, TaskCompletion, now
from services.clock import day_start, local_date, today

QUIZZES_PER_DAY = 3
RECOVERY_COST = 75
REVIEW_GAPS = [1, 3, 7, 16, 35]  # days until a missed question comes back
TASKS = {"concepts", "practice"}


def activity(db: Session, plan_id: int) -> dict[str, Any]:
    tasks: dict[date, set[str]] = defaultdict(set)
    for day, kind in db.execute(select(TaskCompletion.task_date, TaskCompletion.task_type).where(TaskCompletion.plan_id == plan_id)):
        tasks[day].add(kind)
    quizzes: dict[date, int] = defaultdict(int)
    finished = select(QuizRun.finished_at).where(QuizRun.plan_id == plan_id, QuizRun.kind == "daily", QuizRun.finished_at.is_not(None))
    for moment in db.scalars(finished):
        quizzes[local_date(moment)] += 1
    recovered = set(db.scalars(select(StreakRecovery.recovered_date).where(StreakRecovery.plan_id == plan_id)))
    complete = {day for day, kinds in tasks.items() if kinds >= TASKS and quizzes[day] >= QUIZZES_PER_DAY}
    return {"tasks": tasks, "quizzes": quizzes, "recovered": recovered, "complete": complete}


def streak_ending(active: set[date], day: date) -> int:
    length = 0
    while day in active:
        length += 1
        day -= timedelta(days=1)
    return length


def streak(data: dict[str, Any]) -> int:
    active = data["complete"] | data["recovered"]
    # Today still counts as open, so an unfinished day does not break the streak.
    return streak_ending(active, today()) or streak_ending(active, today() - timedelta(days=1))


def longest_streak(data: dict[str, Any]) -> int:
    active = data["complete"] | data["recovered"]
    return max((streak_ending(active, day) for day in active), default=0)


def coins_for(correct: int, total: int) -> int:
    score = correct / total
    return 10 + 5 * correct + (15 if score >= 0.8 else 0) + (25 if score == 1 else 0)


def badges(db: Session, plan_id: int, data: dict[str, Any]) -> list[dict[str, Any]]:
    count, best, coins = db.execute(
        select(func.count(), func.coalesce(func.max(QuizRun.score), 0), func.coalesce(func.sum(QuizRun.coins_earned), 0)).where(
            QuizRun.plan_id == plan_id, QuizRun.finished_at.is_not(None)
        )
    ).one()
    longest = longest_streak(data)
    return [
        {"name": "First Quiz", "goal": "Finish one quiz", "earned": count >= 1},
        {"name": "Sharp Shooter", "goal": "Score 80% or more", "earned": best >= 80},
        {"name": "Perfect Run", "goal": "Score 100%", "earned": best >= 100},
        {"name": "3 Day Flame", "goal": "Reach a 3-day streak", "earned": longest >= 3},
        {"name": "Weekly Warrior", "goal": "Reach a 7-day streak", "earned": longest >= 7},
        {"name": "Coin Collector", "goal": "Earn 250 coins in a plan", "earned": coins >= 250},
    ]


def quizzes_today(db: Session, plan_id: int) -> int:
    start = day_start(today())
    return db.scalar(
        select(func.count()).select_from(QuizRun).where(QuizRun.plan_id == plan_id, QuizRun.kind == "daily", QuizRun.finished_at >= start)
    )


def schedule_review(db: Session, plan_id: int, question_id: str, is_correct: bool) -> None:
    card = db.scalar(select(ReviewCard).where(ReviewCard.plan_id == plan_id, ReviewCard.question_id == question_id))
    if card is None:
        if not is_correct:
            db.add(ReviewCard(plan_id=plan_id, question_id=question_id, due_on=today() + timedelta(days=REVIEW_GAPS[0])))
        return
    if is_correct:
        card.box += 1
        card.due_on = today() + timedelta(days=REVIEW_GAPS[card.box]) if card.box < len(REVIEW_GAPS) else None
    else:
        card.box = 0
        card.misses += 1
        card.due_on = today() + timedelta(days=REVIEW_GAPS[0])


def accuracy_by_topic(db: Session, plan_id: int) -> list[dict[str, Any]]:
    rows = db.execute(
        select(QuizQuestion.topic, func.count(), func.count().filter(QuizAnswer.is_correct))
        .join(QuizQuestion, QuizQuestion.id == QuizAnswer.question_id)
        .where(QuizAnswer.plan_id == plan_id, QuizAnswer.answered_at.is_not(None))
        .group_by(QuizQuestion.topic)
    )
    result = [{"topic": topic, "total": total, "correct": correct, "accuracy": round(100 * correct / total, 1)} for topic, total, correct in rows]
    return sorted(result, key=lambda row: row["accuracy"])


def recent_mistakes(db: Session, plan_id: int, limit: int = 10) -> list[dict[str, Any]]:
    rows = db.execute(
        select(QuizAnswer, QuizQuestion)
        .join(QuizQuestion, QuizQuestion.id == QuizAnswer.question_id)
        .where(QuizAnswer.plan_id == plan_id, QuizAnswer.is_correct.is_(False))
        .order_by(QuizAnswer.answered_at.desc())
        .limit(limit * 3)
    )
    result: dict[str, dict[str, Any]] = {}
    for answer, question in rows:
        result.setdefault(
            question.id,
            {
                "topic": question.topic,
                "subtopic": question.subtopic,
                "question": question.question,
                "selected_text": question.options[answer.selected],
                "correct_text": question.options[question.correct_answer],
                "explanation": question.explanation,
                "date": local_date(answer.answered_at).isoformat(),
            },
        )
    return list(result.values())[:limit]


def finish_run(db: Session, run: QuizRun, coins_owner: Any) -> None:
    correct = db.scalar(select(func.count()).select_from(QuizAnswer).where(QuizAnswer.run_id == run.id, QuizAnswer.is_correct))
    run.correct = correct
    run.score = round(100 * correct / run.total, 1)
    run.coins_earned = coins_for(correct, run.total)
    run.finished_at = now()
    coins_owner.coins += run.coins_earned
