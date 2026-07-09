import json
import csv
import io
import zipfile
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app import schemas, crud, auth, models
from typing import List

router = APIRouter(prefix="/datasets", tags=["datasets"])

@router.post("", response_model=schemas.DatasetResponse)
def create_dataset(
    dataset: schemas.DatasetCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    return crud.create_dataset(db, dataset, current_user.id)

@router.get("", response_model=List[schemas.DatasetResponse])
def list_datasets(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    datasets = crud.get_datasets(db)
    response_list = []
    for d in datasets:
        response_list.append(
            schemas.DatasetResponse(
                id=d.id,
                name=d.name,
                description=d.description,
                filters=d.filters,
                created_at=d.created_at,
                ecg_ids=[e.id for e in d.ecgs]
            )
        )
    return response_list

@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    ds = crud.get_dataset(db, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    crud.delete_dataset(db, dataset_id)
    return None

@router.get("/{dataset_id}/export/{format_type}")
def export_dataset(
    dataset_id: str,
    format_type: str,  # "metadata", "annotations", "combined", "csv", "images"
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    ds = crud.get_dataset(db, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")

    items = ds.ecgs
    safe_name = ds.name.replace(" ", "_")
    dataset_info = {
        "id": ds.id,
        "name": ds.name,
        "description": ds.description,
        "created_at": ds.created_at.isoformat()
    }

    if format_type == "metadata":
        payload = []
        for e in items:
            meta = e.metadata_record
            payload.append({
                "ecg_id": e.id,
                "file_name": e.file_name,
                "patient_id": meta.patient_id if meta else "",
                "age": meta.age if meta else "",
                "gender": meta.gender if meta else "Unknown",
                "heart_condition": meta.heart_condition if meta else "",
                "cardiac_condition": meta.cardiac_condition if meta else "",
                "clinical_notes": meta.clinical_notes if meta else "",
                "hospital": meta.hospital if meta else "",
                "recording_date": meta.recording_date if meta else "",
                "reviewer": meta.reviewer if meta else "",
                "signal_quality": meta.signal_quality if meta else ""
            })
        data = {"dataset": dataset_info, "items": payload}
        content = json.dumps(data, indent=2).encode("utf-8")
        return StreamingResponse(
            io.BytesIO(content),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-metadata.json"'}
        )

    elif format_type == "annotations":
        payload = []
        for e in items:
            anns = []
            for a in e.annotations:
                anns.append({
                    "id": a.id,
                    "shape": a.shape,
                    "color": a.color,
                    "annotation_type": a.annotation_type,
                    "severity": a.severity,
                    "reason": a.reason,
                    "comment": a.comment,
                    "created_at": a.created_at.isoformat()
                })
            payload.append({
                "ecg_id": e.id,
                "file_name": e.file_name,
                "annotations": anns
            })
        data = {"dataset": dataset_info, "items": payload}
        content = json.dumps(data, indent=2).encode("utf-8")
        return StreamingResponse(
            io.BytesIO(content),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-annotations.json"'}
        )

    elif format_type == "combined":
        payload = []
        for e in items:
            meta = e.metadata_record
            anns = []
            for a in e.annotations:
                anns.append({
                    "id": a.id,
                    "shape": a.shape,
                    "color": a.color,
                    "annotation_type": a.annotation_type,
                    "severity": a.severity,
                    "reason": a.reason,
                    "comment": a.comment,
                    "created_at": a.created_at.isoformat()
                })
            payload.append({
                "id": e.id,
                "file_name": e.file_name,
                "file_type": e.file_type,
                "status": e.status,
                "uploaded_at": e.uploaded_at.isoformat(),
                "metadata": {
                    "patient_id": meta.patient_id if meta else "",
                    "age": meta.age if meta else "",
                    "gender": meta.gender if meta else "Unknown",
                    "heart_condition": meta.heart_condition if meta else "",
                    "cardiac_condition": meta.cardiac_condition if meta else "",
                    "clinical_notes": meta.clinical_notes if meta else "",
                    "hospital": meta.hospital if meta else "",
                    "recording_date": meta.recording_date if meta else "",
                    "reviewer": meta.reviewer if meta else "",
                    "signal_quality": meta.signal_quality if meta else ""
                } if meta else None,
                "annotations": anns
            })
        data = {"dataset": dataset_info, "items": payload}
        content = json.dumps(data, indent=2).encode("utf-8")
        return StreamingResponse(
            io.BytesIO(content),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-combined.json"'}
        )

    elif format_type == "csv":
        stream = io.StringIO()
        writer = csv.writer(stream)
        csv_headers = [
            "ecg_id", "file_name", "patient_id", "age", "gender",
            "heart_condition", "cardiac_condition", "clinical_notes",
            "hospital", "recording_date", "reviewer", "signal_quality",
            "annotation_count", "status"
        ]
        writer.writerow(csv_headers)
        for e in items:
            meta = e.metadata_record
            row = [
                e.id,
                e.file_name,
                meta.patient_id if meta else "",
                meta.age if meta else "",
                meta.gender if meta else "Unknown",
                meta.heart_condition if meta else "",
                meta.cardiac_condition if meta else "",
                meta.clinical_notes if meta else "",
                meta.hospital if meta else "",
                meta.recording_date if meta else "",
                meta.reviewer if meta else "",
                meta.signal_quality if meta else "",
                len(e.annotations),
                e.status
            ]
            writer.writerow(row)
        content = stream.getvalue().encode("utf-8")
        return StreamingResponse(
            io.BytesIO(content),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-summary.csv"'}
        )

    elif format_type == "images":
        from app.storage import get_storage_provider
        storage = get_storage_provider()
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for e in items:
                try:
                    file_bytes = storage.get_file(e.image_path)
                    ext = e.image_path.rsplit(".", 1)[-1] if "." in e.image_path else "png"
                    arc_name = f"{e.metadata_record.patient_id or e.id}.{ext}" if e.metadata_record else f"{e.id}.{ext}"
                    zf.writestr(arc_name, file_bytes)
                except Exception:
                    pass  # Skip files that cannot be retrieved
        zip_buffer.seek(0)
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-images.zip"'}
        )

    else:
        raise HTTPException(status_code=400, detail="Invalid export format. Use: metadata, annotations, combined, csv, images")
