import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, BackgroundTasks
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app import schemas, crud, auth, models, roi
from app.config import settings
from app.storage import get_storage_provider
from typing import List, Optional
import io
import uuid

router = APIRouter(prefix="/ecgs", tags=["ecgs"])
storage = get_storage_provider()

@router.post("/upload", response_model=schemas.ECGRecordResponse)
async def upload_ecg(
    file: UploadFile = File(...),
    file_type: str = Form(...),  # "image" or "pdf"
    patient_id: Optional[str] = Form(""),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    # Validate file type extension
    filename = file.filename
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".png", ".jpg", ".jpeg", ".pdf"]:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload PNG, JPG, JPEG, or PDF."
        )

    # Read file content
    contents = await file.read()
    
    # Extract ROI (ECG graph region) using OpenCV
    cropped_contents = roi.extract_ecg_roi(contents)
    
    # Save file using Google Drive Storage Provider
    # Naming convention: {patient_id}.png if provided, else a unique uuid
    if patient_id:
        store_filename = f"{patient_id}.png"
    else:
        store_filename = f"{uuid.uuid4().hex}.png"
        
    file_key = storage.save_file(cropped_contents, store_filename)
    
    # Generate static file URL (which will stream the file content from Google Drive)
    image_url = f"{settings.API_V1_STR}/ecgs/file/{file_key}" if 'settings' in globals() else f"/api/ecgs/file/{file_key}"
    
    # Create DB entry with patient ID immediately seeded in metadata
    db_ecg = crud.create_ecg_record(
        db=db,
        file_name=filename,
        file_type=file_type,
        image_path=file_key,
        user_id=current_user.id,
        patient_id=patient_id
    )
    
    # Build complete response
    return schemas.ECGRecordResponse(
        id=db_ecg.id,
        file_name=db_ecg.file_name,
        file_type=db_ecg.file_type,
        status=db_ecg.status,
        image_url=image_url,
        uploaded_at=db_ecg.uploaded_at,
        metadata=db_ecg.metadata_record,
        annotations=[],
        user_id=db_ecg.user_id
    )

@router.get("", response_model=List[schemas.ECGRecordResponse])
def list_ecgs(
    q: Optional[str] = None,
    heart_condition: Optional[str] = None,
    hospital: Optional[str] = None,
    reviewer: Optional[str] = None,
    signal_quality: Optional[str] = None,
    status: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    ecgs = crud.get_ecgs(
        db=db,
        q=q,
        heart_condition=heart_condition,
        hospital=hospital,
        reviewer=reviewer,
        signal_quality=signal_quality,
        status=status,
        from_date=from_date,
        to_date=to_date
    )
    
    response_list = []
    for e in ecgs:
        image_url = f"/api/ecgs/file/{e.image_path}"
        response_list.append(
            schemas.ECGRecordResponse(
                id=e.id,
                file_name=e.file_name,
                file_type=e.file_type,
                status=e.status,
                image_url=image_url,
                uploaded_at=e.uploaded_at,
                metadata=e.metadata_record,
                annotations=e.annotations,
                user_id=e.user_id
            )
        )
    return response_list

@router.get("/{ecg_id}", response_model=schemas.ECGRecordResponse)
def get_ecg(
    ecg_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    e = crud.get_ecg_record(db, ecg_id)
    if not e:
        raise HTTPException(status_code=404, detail="ECG Record not found")
        
    image_url = f"/api/ecgs/file/{e.image_path}"
    return schemas.ECGRecordResponse(
        id=e.id,
        file_name=e.file_name,
        file_type=e.file_type,
        status=e.status,
        image_url=image_url,
        uploaded_at=e.uploaded_at,
        metadata=e.metadata_record,
        annotations=e.annotations,
        user_id=e.user_id
    )

@router.put("/{ecg_id}/metadata", response_model=schemas.MetadataResponse)
def update_metadata(
    ecg_id: str,
    meta_patch: schemas.MetadataUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    # Fetch old metadata to check if patient_id changed
    db_ecg = crud.get_ecg_record(db, ecg_id)
    if not db_ecg:
        raise HTTPException(status_code=404, detail="ECG Record not found")
        
    old_patient_id = db_ecg.metadata_record.patient_id if db_ecg.metadata_record else ""
    
    db_meta = crud.update_ecg_metadata(db, ecg_id, meta_patch)
    if not db_meta:
        raise HTTPException(status_code=404, detail="ECG Metadata not found")
        
    new_patient_id = db_meta.patient_id
    
    # If patient ID changed and is not empty, rename Google Drive file
    if new_patient_id and new_patient_id != old_patient_id:
        new_filename = f"{new_patient_id}.png"
        success = storage.rename_file(db_ecg.image_path, new_filename)
        if success:
            # If using mock storage, update path in database as name changes
            if db_ecg.image_path.startswith("mock_drive_"):
                db_ecg.image_path = f"mock_drive_{new_filename}"
                db.commit()
                
    return db_meta

@router.put("/{ecg_id}/status", response_model=schemas.ECGRecordResponse)
def update_status(
    ecg_id: str,
    status_update: schemas.ECGRecordBase,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    db_ecg = crud.update_ecg_status(db, ecg_id, status_update.status)
    if not db_ecg:
        raise HTTPException(status_code=404, detail="ECG Record not found")
        
    image_url = f"/api/ecgs/file/{db_ecg.image_path}"
    return schemas.ECGRecordResponse(
        id=db_ecg.id,
        file_name=db_ecg.file_name,
        file_type=db_ecg.file_type,
        status=db_ecg.status,
        image_url=image_url,
        uploaded_at=db_ecg.uploaded_at,
        metadata=db_ecg.metadata_record,
        annotations=db_ecg.annotations,
        user_id=db_ecg.user_id
    )

@router.delete("/{ecg_id}", status_code=204)
def delete_ecg(
    ecg_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    db_ecg = crud.get_ecg_record(db, ecg_id)
    if not db_ecg:
        raise HTTPException(status_code=404, detail="ECG Record not found")
        
    image_path = db_ecg.image_path
    
    # Delete from DB first
    crud.delete_ecg_record(db, ecg_id)
    
    # Delete physical file in background
    if image_path:
        background_tasks.add_task(storage.delete_file, image_path)
    
    return None

@router.get("/file/{file_key}")
def serve_file(
    file_key: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    try:
        file_bytes = storage.get_file(file_key)
        return StreamingResponse(io.BytesIO(file_bytes), media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=404, detail="File not found on storage")
