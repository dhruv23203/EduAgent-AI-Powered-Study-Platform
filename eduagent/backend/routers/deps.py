from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import StudyPlan, User
from services.security import current_user


def owned_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> StudyPlan:
    """Every plan route goes through here, so a learner can only ever reach their own data."""
    plan = db.get(StudyPlan, plan_id)
    if plan is None or plan.user_id != user.id:
        raise HTTPException(status_code=404, detail="Plan not found.")
    return plan
