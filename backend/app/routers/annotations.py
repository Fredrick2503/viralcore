from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import schemas, crud, auth, models
from typing import List

router = APIRouter(prefix="/ecgs", tags=["annotations"])

@router.put("/{ecg_id}/annotations", response_model=List[schemas.AnnotationResponse])
def sync_annotations(
    ecg_id: str,
    annotations: List[schemas.AnnotationCreate],
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    ecg = crud.get_ecg_record(db, ecg_id)
    if not ecg:
        raise HTTPException(status_code=404, detail="ECG Record not found")
        
    return crud.set_annotations(db, ecg_id, annotations)
