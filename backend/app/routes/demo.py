from fastapi import APIRouter

from ..seed import reset_and_seed

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/reset")
def reset():
    return {"message": "Demo data reset.", "seeded": reset_and_seed()}
