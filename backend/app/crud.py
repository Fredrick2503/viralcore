from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from app import models, schemas
from app.auth import get_password_hash
from typing import List, Optional
from datetime import datetime

# --- User CRUD ---
def get_user(db: Session, user_id: str):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    # Set a dummy hashed password so they can't log in without setting it first
    # This prevents someone from logging in if hashed_password was empty.
    # We use a placeholder that will never match a bcrypt hash.
    dummy_pw = "!" 
    db_user = models.User(
        email=user.email,
        name=user.name,
        hashed_password=dummy_pw,
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

# --- ECGRecord & Metadata CRUD ---
def get_ecg_record(db: Session, ecg_id: str):
    return db.query(models.ECGRecord).filter(models.ECGRecord.id == ecg_id).first()

def create_ecg_record(db: Session, file_name: str, file_type: str, image_path: str, user_id: Optional[str] = None, patient_id: str = ""):
    import uuid
    # Create the record
    db_ecg = models.ECGRecord(
        file_name=file_name,
        file_type=file_type,
        image_path=image_path,
        status="Pending",
        user_id=user_id
    )
    db.add(db_ecg)
    db.commit()
    db.refresh(db_ecg)

    reviewer_name = ""
    if user_id:
        user = get_user(db, user_id)
        if user:
            reviewer_name = user.name

    if not patient_id:
        patient_id = f"PT-{uuid.uuid4().hex[:6].upper()}"

    # Initialize metadata for this record with provided patient_id
    db_meta = models.Metadata(
        ecg_id=db_ecg.id,
        patient_id=patient_id,
        age="",
        gender="Unknown",
        heart_condition="",
        cardiac_condition="",
        clinical_notes="",
        hospital="",
        recording_date=datetime.now().strftime("%Y-%m-%d"),
        reviewer=reviewer_name,
        signal_quality=""
    )
    db.add(db_meta)
    db.commit()
    db.refresh(db_ecg)
    return db_ecg

def get_ecgs(
    db: Session,
    q: Optional[str] = None,
    heart_condition: Optional[str] = None,
    hospital: Optional[str] = None,
    reviewer: Optional[str] = None,
    signal_quality: Optional[str] = None,
    status: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
):
    query = db.query(models.ECGRecord).join(models.Metadata)

    # General search query on filename or patient ID
    if q:
        search_filter = or_(
            models.ECGRecord.file_name.ilike(f"%{q}%"),
            models.Metadata.patient_id.ilike(f"%{q}%")
        )
        query = query.filter(search_filter)

    # Specific metadata filters
    if heart_condition and heart_condition != "__any":
        query = query.filter(models.Metadata.heart_condition == heart_condition)
    if hospital and hospital != "__any":
        query = query.filter(models.Metadata.hospital == hospital)
    if reviewer and reviewer != "__any":
        query = query.filter(models.Metadata.reviewer == reviewer)
    if signal_quality and signal_quality != "__any":
        query = query.filter(models.Metadata.signal_quality == signal_quality)
    if status and status != "__any":
        query = query.filter(models.ECGRecord.status == status)

    # Date range filters (applies to uploaded_at or recording_date depending on preference. Let's use uploaded_at)
    if from_date:
        try:
            fd = datetime.strptime(from_date, "%Y-%m-%d")
            query = query.filter(models.ECGRecord.uploaded_at >= fd)
        except ValueError:
            pass
    if to_date:
        try:
            td = datetime.strptime(to_date, "%Y-%m-%d")
            query = query.filter(models.ECGRecord.uploaded_at <= td)
        except ValueError:
            pass

    return query.order_by(models.ECGRecord.uploaded_at.desc()).all()

def update_ecg_metadata(db: Session, ecg_id: str, meta_patch: schemas.MetadataUpdate):
    db_meta = db.query(models.Metadata).filter(models.Metadata.ecg_id == ecg_id).first()
    if not db_meta:
        return None
    
    # Update fields
    for key, value in meta_patch.dict(exclude_unset=True).items():
        setattr(db_meta, key, value)
        
    db.commit()
    db.refresh(db_meta)
    return db_meta

def update_ecg_status(db: Session, ecg_id: str, status: str):
    db_ecg = get_ecg_record(db, ecg_id)
    if db_ecg:
        db_ecg.status = status
        db.commit()
        db.refresh(db_ecg)
    return db_ecg

def delete_ecg_record(db: Session, ecg_id: str):
    db_ecg = get_ecg_record(db, ecg_id)
    if db_ecg:
        db.delete(db_ecg)
        db.commit()
        return True
    return False

# --- Annotation CRUD ---
def set_annotations(db: Session, ecg_id: str, annotations: List[schemas.AnnotationCreate]):
    # Delete existing annotations
    db.query(models.Annotation).filter(models.Annotation.ecg_id == ecg_id).delete()
    
    # Insert new annotations
    db_annotations = []
    for ann in annotations:
        db_ann = models.Annotation(
            id=ann.id or None,  # Keep client ID if passed
            ecg_id=ecg_id,
            shape=ann.shape,
            color=ann.color,
            annotation_type=ann.annotation_type,
            severity=ann.severity,
            reason=ann.reason,
            comment=ann.comment
        )
        db.add(db_ann)
        db_annotations.append(db_ann)
        
    # Automatically update status to 'In Progress' if annotations were added
    db_ecg = get_ecg_record(db, ecg_id)
    if db_ecg and db_ecg.status == "Pending" and len(annotations) > 0:
        db_ecg.status = "In Progress"
        
    db.commit()
    return db_annotations

# --- Dataset CRUD ---
def create_dataset(db: Session, ds_data: schemas.DatasetCreate, user_id: Optional[str] = None):
    db_dataset = models.Dataset(
        name=ds_data.name,
        description=ds_data.description,
        filters=ds_data.filters,
        user_id=user_id
    )
    
    # Associate selected ECG records
    ecgs = db.query(models.ECGRecord).filter(models.ECGRecord.id.in_(ds_data.ecg_ids)).all()
    db_dataset.ecgs = ecgs
    
    db.add(db_dataset)
    db.commit()
    db.refresh(db_dataset)
    return db_dataset

def get_datasets(db: Session):
    return db.query(models.Dataset).order_by(models.Dataset.created_at.desc()).all()

def get_dataset(db: Session, dataset_id: str):
    return db.query(models.Dataset).filter(models.Dataset.id == dataset_id).first()

def delete_dataset(db: Session, dataset_id: str):
    db_dataset = get_dataset(db, dataset_id)
    if db_dataset:
        db.delete(db_dataset)
        db.commit()
        return True
    return False

# --- Admin CRUD ---
def get_all_users(db: Session):
    return db.query(models.User).order_by(models.User.name).all()

def update_user(db: Session, user_id: str, patch: "schemas.AdminUserUpdate"):
    from app.auth import get_password_hash as hash_pw
    db_user = get_user(db, user_id)
    if not db_user:
        return None
    if patch.name is not None:
        db_user.name = patch.name
    if patch.email is not None:
        db_user.email = patch.email
    if patch.role is not None:
        db_user.role = patch.role
    if patch.password is not None:
        db_user.hashed_password = hash_pw(patch.password)
    db.commit()
    db.refresh(db_user)
    return db_user

def delete_user(db: Session, user_id: str):
    db_user = get_user(db, user_id)
    if db_user:
        db.delete(db_user)
        db.commit()
        return True
    return False

def get_platform_stats(db: Session):
    from sqlalchemy import func
    total_users = db.query(func.count(models.User.id)).scalar()
    total_ecgs = db.query(func.count(models.ECGRecord.id)).scalar()
    total_annotations = db.query(func.count(models.Annotation.id)).scalar()
    total_datasets = db.query(func.count(models.Dataset.id)).scalar()
    completed_ecgs = db.query(func.count(models.ECGRecord.id)).filter(models.ECGRecord.status == "Completed").scalar()
    pending_ecgs = db.query(func.count(models.ECGRecord.id)).filter(models.ECGRecord.status == "Pending").scalar()
    in_progress_ecgs = db.query(func.count(models.ECGRecord.id)).filter(models.ECGRecord.status == "In Progress").scalar()
    completion_pct = round((completed_ecgs / total_ecgs * 100), 1) if total_ecgs > 0 else 0.0
    return {
        "total_users": total_users,
        "total_ecgs": total_ecgs,
        "total_annotations": total_annotations,
        "total_datasets": total_datasets,
        "completed_ecgs": completed_ecgs,
        "pending_ecgs": pending_ecgs,
        "in_progress_ecgs": in_progress_ecgs,
        "completion_pct": completion_pct,
    }

def get_ecg_timeline(db: Session, days: int = 30):
    from sqlalchemy import func, text
    from datetime import datetime, timedelta
    results = (
        db.query(
            func.date(models.ECGRecord.uploaded_at).label("date"),
            func.count(models.ECGRecord.id).label("count"),
        )
        .filter(models.ECGRecord.uploaded_at >= datetime.utcnow() - timedelta(days=days))
        .group_by(func.date(models.ECGRecord.uploaded_at))
        .order_by(func.date(models.ECGRecord.uploaded_at))
        .all()
    )
    return [{"date": str(r.date), "count": r.count} for r in results]

def get_user_contributions(db: Session):
    from sqlalchemy import func
    users = db.query(models.User).all()
    contributions = []
    for u in users:
        ecg_count = len(u.ecgs)
        annotation_count = sum(len(e.annotations) for e in u.ecgs)
        completed_count = sum(1 for e in u.ecgs if e.status == "Completed")
        contributions.append({
            "user_id": u.id,
            "user_name": u.name,
            "user_email": u.email,
            "ecg_count": ecg_count,
            "annotation_count": annotation_count,
            "completed_count": completed_count,
        })
    return contributions

