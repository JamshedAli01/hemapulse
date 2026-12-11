from datetime import datetime, timezone
from io import StringIO
import csv
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models.admin_audit import AdminAuditLog
from app.models.ai_request_analysis import AIRequestAnalysis
from app.models.blood_request import BloodRequest
from app.models.donation import Donation
from app.models.donation_qr_token import DonationQRToken
from app.models.donor import Donor
from app.models.donor_response import DonorResponse
from app.models.enums import (
    BloodGroup,
    DonationStatus,
    NotificationStatus,
    RequestStatus,
    RequestUrgency,
    UserRole,
)
from app.models.hospital import Hospital
from app.models.notification import Notification
from app.models.request_match import RequestMatch
from app.models.user import User
from app.services.matching import create_request_matches

router = APIRouter(prefix="/api/admin", tags=["Administration"])
_ADMIN_ACCESS_ADVISORY_LOCK_KEY = 0x48454D415F41444D


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class HospitalUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    phone: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_verified: Optional[bool] = None
    is_active: Optional[bool] = None


class RequestUpdateAdmin(BaseModel):
    hospital_id: Optional[int] = None
    blood_group: Optional[BloodGroup] = None
    units_required: Optional[int] = Field(default=None, ge=1)
    units_fulfilled: Optional[int] = Field(default=None, ge=0)
    required_before: Optional[datetime] = None
    description: Optional[str] = None
    urgency: Optional[RequestUrgency] = None
    status: Optional[RequestStatus] = None
    verification_notes: Optional[str] = None


class DonationUpdate(BaseModel):
    status: Optional[DonationStatus] = None
    units: Optional[int] = Field(default=None, ge=1)


def _audit(
    db: Session,
    request: Request,
    administrator: User,
    action: str,
    entity_type: str,
    entity_id: Any,
    previous: Optional[dict] = None,
    new: Optional[dict] = None,
) -> None:
    db.add(
        AdminAuditLog(
            administrator_id=administrator.id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            previous_values=previous,
            new_values=new,
            request_method=request.method,
            request_path=str(request.url.path),
        )
    )


def _active_admin_count(db: Session) -> int:
    active_admins = (
        db.query(User)
        .filter(User.role == UserRole.ADMIN, User.is_active == True)
        .with_for_update()
        .all()
    )
    return len(active_admins)


def _lock_admin_access_changes(db: Session) -> None:
    db.execute(
        text("SELECT pg_advisory_xact_lock(:lock_key)"),
        {"lock_key": _ADMIN_ACCESS_ADVISORY_LOCK_KEY},
    )


def _final_admin_change_reason(target: User, updates: dict, active_admin_count: int) -> Optional[str]:
    role_is_removed = (
        "role" in updates
        and updates["role"] is not None
        and updates["role"] != UserRole.ADMIN
        and target.role == UserRole.ADMIN
    )
    access_is_removed = (
        "is_active" in updates
        and updates["is_active"] is False
        and target.is_active
        and target.role == UserRole.ADMIN
    )
    if not (role_is_removed or access_is_removed):
        return None
    if active_admin_count <= 1:
        if role_is_removed:
            return "Cannot demote the final active administrator"
        return "Cannot suspend the final active administrator"
    return None


def _reject_final_admin_change(
    db: Session,
    http_request: Request,
    admin: User,
    target: User,
    action: str,
    reason: str,
    attempted: dict,
) -> None:
    administrator_id = admin.id
    target_id = target.id
    previous = {
        "name": target.name,
        "email": target.email,
        "role": target.role.value,
        "is_active": target.is_active,
    }
    db.rollback()
    db.add(
        AdminAuditLog(
            administrator_id=administrator_id,
            action=f"REJECT_{action}",
            entity_type="User",
            entity_id=str(target_id),
            previous_values=previous,
            new_values={"attempted": attempted, "reason": reason},
            request_method=http_request.method,
            request_path=str(http_request.url.path),
        )
    )
    db.commit()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=reason)


@router.get("/summary")
def admin_summary(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pending = db.query(BloodRequest).filter(BloodRequest.status == RequestStatus.PENDING).count()
    verified = db.query(BloodRequest).filter(BloodRequest.verified == True).count()
    available_donors = db.query(Donor).filter(Donor.is_available == True, Donor.is_eligible == True).count()
    return {
        "total_users": db.query(User).count(),
        "total_donors": db.query(Donor).count(),
        "total_requesters": db.query(User).filter(User.role == UserRole.REQUESTER).count(),
        "total_hospitals": db.query(Hospital).count(),
        "total_blood_requests": db.query(BloodRequest).count(),
        "pending_blood_requests": pending,
        "verified_requests": verified,
        "fulfilled_requests": db.query(BloodRequest).filter(BloodRequest.status == RequestStatus.FULFILLED).count(),
        "available_donors": available_donors,
        "total_donations": db.query(Donation).count(),
        "active_donor_matches": db.query(RequestMatch).join(DonorResponse, (DonorResponse.request_id == RequestMatch.request_id) & (DonorResponse.donor_id == RequestMatch.donor_id), isouter=True).filter(DonorResponse.id == None).count(),
        "pending_notifications": db.query(Notification).filter(Notification.status == "PENDING").count(),
    }


@router.get("/users")
def list_users(
    search: Optional[str] = None,
    role: Optional[UserRole] = None,
    is_active: Optional[bool] = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = db.query(User)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(User.name.ilike(term), User.email.ilike(term), User.phone.ilike(term)))
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    total = query.count()
    users = query.order_by(User.created_at.desc()).offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "phone": u.phone,
                "role": u.role.value,
                "is_active": u.is_active,
                "created_at": u.created_at,
                "updated_at": u.updated_at,
            }
            for u in users
        ],
    }


@router.get("/users/{user_id}")
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role.value,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    updates = payload.model_dump(exclude_unset=True)
    if (
        (
            "role" in updates
            and updates["role"] is not None
            and updates["role"] != UserRole.ADMIN
        )
        or updates.get("is_active") is False
    ):
        _lock_admin_access_changes(db)

    user = db.query(User).filter(User.id == user_id).with_for_update().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    previous = {
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role.value,
        "is_active": user.is_active,
    }
    reason = _final_admin_change_reason(user, updates, _active_admin_count(db))
    if reason:
        role_is_removed = (
            "role" in updates
            and updates["role"] is not None
            and updates["role"] != UserRole.ADMIN
            and user.role == UserRole.ADMIN
        )
        attempted_action = "demote" if role_is_removed else "suspend"
        _reject_final_admin_change(
            db,
            http_request,
            admin,
            user,
            attempted_action.upper(),
            reason,
            updates,
        )

    for field, value in updates.items():
        setattr(user, field, value)
    db.flush()
    new = {
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role.value,
        "is_active": user.is_active,
    }
    _audit(db, http_request, admin, "UPDATE_USER", "User", user.id, previous, new)
    db.commit()
    db.refresh(user)
    return get_user(user.id, db, admin)


@router.post("/users/{user_id}/confirm-role-change")
def confirm_role_change(
    user_id: int,
    payload: UserUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if payload.role is None:
        raise HTTPException(status_code=422, detail="role is required")
    return update_user(user_id, payload, http_request, db, admin)


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _lock_admin_access_changes(db)
    user = db.query(User).filter(User.id == user_id).with_for_update().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == UserRole.ADMIN and user.is_active and _active_admin_count(db) <= 1:
        _reject_final_admin_change(
            db,
            http_request,
            admin,
            user,
            "DELETE",
            "Cannot delete the final active administrator",
            {"delete": True},
        )
    previous = {"name": user.name, "email": user.email, "role": user.role.value, "is_active": user.is_active}
    _audit(db, http_request, admin, "DELETE_USER", "User", user.id, previous, None)
    db.delete(user)
    db.commit()
    return {"detail": "User deleted"}


@router.get("/donors")
def list_donors(
    search: Optional[str] = None,
    blood_group: Optional[BloodGroup] = None,
    city: Optional[str] = None,
    is_available: Optional[bool] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = db.query(Donor).join(User, User.id == Donor.user_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(User.name.ilike(term), User.email.ilike(term), User.phone.ilike(term)))
    if blood_group:
        query = query.filter(Donor.blood_group == blood_group)
    if city:
        query = query.filter(Donor.city.ilike(f"%{city.strip()}%"))
    if is_available is not None:
        query = query.filter(Donor.is_available == is_available)
    return [
        {
            "id": d.id,
            "user_id": d.user_id,
            "name": d.user.name,
            "email": d.user.email,
            "phone": d.user.phone,
            "blood_group": d.blood_group.value,
            "city": d.city,
            "is_available": d.is_available,
            "is_eligible": d.is_eligible,
            "last_donation_date": d.last_donation_date,
        }
        for d in query.order_by(Donor.updated_at.desc()).all()
    ]


@router.patch("/donors/{donor_id}")
def update_donor(
    donor_id: int,
    payload: dict,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    donor = db.query(Donor).filter(Donor.id == donor_id).with_for_update().first()
    if not donor:
        raise HTTPException(status_code=404, detail="Donor not found")
    allowed = {"blood_group", "city", "latitude", "longitude", "is_available", "is_eligible", "last_donation_date"}
    previous = {"blood_group": donor.blood_group.value, "city": donor.city, "is_available": donor.is_available, "is_eligible": donor.is_eligible}
    updates = {k: v for k, v in payload.items() if k in allowed}
    for field, value in updates.items():
        setattr(donor, field, value)
    db.flush()
    new = {"blood_group": donor.blood_group.value, "city": donor.city, "is_available": donor.is_available, "is_eligible": donor.is_eligible}
    _audit(db, http_request, admin, "UPDATE_DONOR", "Donor", donor.id, previous, new)
    db.commit()
    db.refresh(donor)
    return {"id": donor.id, "blood_group": donor.blood_group.value, "city": donor.city, "is_available": donor.is_available, "is_eligible": donor.is_eligible}


@router.get("/requests")
def list_requests(
    search: Optional[str] = None,
    status_filter: Optional[RequestStatus] = None,
    blood_group: Optional[BloodGroup] = None,
    urgency: Optional[RequestUrgency] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = db.query(BloodRequest).join(Hospital)
    if status_filter:
        query = query.filter(BloodRequest.status == status_filter)
    if blood_group:
        query = query.filter(BloodRequest.blood_group == blood_group)
    if urgency:
        query = query.filter(BloodRequest.urgency == urgency)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(Hospital.name.ilike(term), Hospital.city.ilike(term), BloodRequest.description.ilike(term)))
    return [
        {
            "id": r.id,
            "hospital": r.hospital.name,
            "hospital_id": r.hospital_id,
            "blood_group": r.blood_group.value,
            "units_required": r.units_required,
            "units_fulfilled": r.units_fulfilled,
            "status": r.status.value,
            "urgency": r.urgency.value,
            "verified": r.verified,
            "required_before": r.required_before,
            "created_at": r.created_at,
        }
        for r in query.order_by(BloodRequest.created_at.desc()).all()
    ]


@router.patch("/requests/{request_id}")
def update_request_admin(
    request_id: int,
    payload: RequestUpdateAdmin,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    req = db.query(BloodRequest).filter(BloodRequest.id == request_id).with_for_update().first()
    if not req:
        raise HTTPException(status_code=404, detail="Blood request not found")
    previous = {"status": req.status.value, "urgency": req.urgency.value, "units_required": req.units_required, "units_fulfilled": req.units_fulfilled}
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(req, field, value)
    db.flush()
    new = {"status": req.status.value, "urgency": req.urgency.value, "units_required": req.units_required, "units_fulfilled": req.units_fulfilled}
    _audit(db, http_request, admin, "UPDATE_REQUEST", "BloodRequest", req.id, previous, new)
    db.commit()
    db.refresh(req)
    return {"id": req.id, "status": req.status.value, "urgency": req.urgency.value}


@router.post("/requests/{request_id}/verify")
def verify_request(
    request_id: int,
    http_request: Request,
    notes: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    req = db.query(BloodRequest).filter(BloodRequest.id == request_id).with_for_update().first()
    if not req:
        raise HTTPException(status_code=404, detail="Blood request not found")
    previous = {"verified": req.verified, "status": req.status.value}
    req.verified = True
    req.status = RequestStatus.VERIFIED
    req.verified_at = datetime.now(timezone.utc)
    req.verified_by_user_id = admin.id
    req.verification_notes = notes
    _audit(db, http_request, admin, "VERIFY_REQUEST", "BloodRequest", req.id, previous, {"verified": True, "status": "VERIFIED"})
    db.commit()
    return {"id": req.id, "verified": True, "status": "VERIFIED"}


@router.post("/requests/{request_id}/cancel")
def cancel_request_admin(
    request_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    req = db.query(BloodRequest).filter(BloodRequest.id == request_id).with_for_update().first()
    if not req:
        raise HTTPException(status_code=404, detail="Blood request not found")
    if req.status in {RequestStatus.CANCELLED, RequestStatus.FULFILLED}:
        raise HTTPException(status_code=409, detail="Request can no longer be cancelled")
    previous = {"status": req.status.value}
    req.status = RequestStatus.CANCELLED
    req.cancelled_at = datetime.now(timezone.utc)
    _audit(db, http_request, admin, "CANCEL_REQUEST", "BloodRequest", req.id, previous, {"status": "CANCELLED"})
    db.commit()
    return {"id": req.id, "status": "CANCELLED"}


@router.get("/hospitals")
def list_hospitals_admin(
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = db.query(Hospital)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(Hospital.name.ilike(term), Hospital.city.ilike(term), Hospital.address.ilike(term)))
    return [
        {
            "id": h.id,
            "name": h.name,
            "address": h.address,
            "city": h.city,
            "phone": h.phone,
            "latitude": h.latitude,
            "longitude": h.longitude,
            "request_count": len(h.blood_requests),
            "is_verified": h.is_verified,
            "is_active": h.is_active,
            "created_at": h.created_at,
        }
        for h in query.order_by(Hospital.name).all()
    ]


@router.patch("/hospitals/{hospital_id}")
def update_hospital_admin(
    hospital_id: int,
    payload: HospitalUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    hospital = db.query(Hospital).filter(Hospital.id == hospital_id).with_for_update().first()
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital not found")
    previous = {"name": hospital.name, "address": hospital.address, "city": hospital.city, "phone": hospital.phone}
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(hospital, field, value)
    db.flush()
    new = {"name": hospital.name, "address": hospital.address, "city": hospital.city, "phone": hospital.phone}
    _audit(db, http_request, admin, "UPDATE_HOSPITAL", "Hospital", hospital.id, previous, new)
    db.commit()
    db.refresh(hospital)
    return {"id": hospital.id, "name": hospital.name, "city": hospital.city}


@router.post("/hospitals")
def create_hospital_admin(
    payload: HospitalUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if not payload.name or not payload.address or not payload.city or payload.latitude is None or payload.longitude is None:
        raise HTTPException(status_code=422, detail="name, address, city, latitude and longitude are required")
    hospital = Hospital(
        name=payload.name,
        address=payload.address,
        city=payload.city,
        phone=payload.phone,
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    db.add(hospital)
    db.flush()
    _audit(db, http_request, admin, "CREATE_HOSPITAL", "Hospital", hospital.id, None, {"name": hospital.name, "city": hospital.city})
    db.commit()
    db.refresh(hospital)
    return {"id": hospital.id, "name": hospital.name, "city": hospital.city}


@router.get("/matches")
def list_matches(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = db.query(RequestMatch).order_by(RequestMatch.matched_at.desc()).all()
    items = []
    for match in rows:
        response = db.query(DonorResponse).filter(
            DonorResponse.request_id == match.request_id,
            DonorResponse.donor_id == match.donor_id,
        ).first()
        items.append({
            "id": match.id,
            "request_id": match.request_id,
            "donor_id": match.donor_id,
            "donor_name": match.donor.user.name,
            "blood_group": match.donor.blood_group.value,
            "distance_km": float(match.distance_km) if match.distance_km is not None else None,
            "total_score": float(match.total_score) if match.total_score is not None else None,
            "response": response.status.value if response else "PENDING",
            "matched_at": match.matched_at,
        })
    return {"total": len(items), "items": items}


@router.delete("/matches/{match_id}")
def cancel_match(
    match_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    match = db.query(RequestMatch).filter(RequestMatch.id == match_id).with_for_update().first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    previous = {"request_id": match.request_id, "donor_id": match.donor_id}
    _audit(db, http_request, admin, "CANCEL_MATCH", "RequestMatch", match.id, previous, None)
    db.delete(match)
    db.commit()
    return {"detail": "Match cancelled"}


@router.post("/requests/{request_id}/run-matching")
def rerun_matching(
    request_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    req = db.query(BloodRequest).filter(BloodRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Blood request not found")
    db.query(RequestMatch).filter(RequestMatch.request_id == request_id).delete(synchronize_session=False)
    db.flush()
    matches = create_request_matches(db, req)
    _audit(db, http_request, admin, "RUN_MATCHING", "BloodRequest", req.id, None, {"match_count": len(matches)})
    db.commit()
    return {"match_count": len(matches)}


@router.get("/donations")
def list_donations(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = db.query(Donation).order_by(Donation.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "request_id": d.request_id,
            "donor_id": d.donor_id,
            "donor_name": d.donor.user.name,
            "units": d.units,
            "status": d.status.value,
            "confirmation_method": d.confirmation_method.value if d.confirmation_method else None,
            "scheduled_at": d.scheduled_at,
            "confirmed_at": d.confirmed_at,
            "qr_used": d.qr_token.used_at.isoformat() if d.qr_token and d.qr_token.used_at else None,
        }
        for d in rows
    ]


@router.patch("/donations/{donation_id}")
def update_donation(
    donation_id: int,
    payload: DonationUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    donation = db.query(Donation).filter(Donation.id == donation_id).with_for_update().first()
    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found")
    previous = {"status": donation.status.value, "units": donation.units}
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(donation, field, value)
    db.flush()
    new = {"status": donation.status.value, "units": donation.units}
    _audit(db, http_request, admin, "CORRECT_DONATION", "Donation", donation.id, previous, new)
    db.commit()
    db.refresh(donation)
    return {"id": donation.id, "status": donation.status.value, "units": donation.units}


@router.get("/notifications")
def list_notifications_admin(
    status_filter: Optional[str] = None,
    recipient_id: Optional[int] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = db.query(Notification)
    if status_filter:
        query = query.filter(Notification.status == status_filter)
    if recipient_id:
        query = query.filter(Notification.recipient_user_id == recipient_id)
    return [
        {
            "id": n.id,
            "recipient_user_id": n.recipient_user_id,
            "channel": n.channel.value,
            "status": n.status.value,
            "title": n.title,
            "message": n.message,
            "failure_reason": n.failure_reason,
            "created_at": n.created_at,
        }
        for n in query.order_by(Notification.created_at.desc()).all()
    ]


@router.post("/notifications/{notification_id}/retry")
def retry_notification(
    notification_id: int,
    http_request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.status.value != "FAILED":
        raise HTTPException(status_code=409, detail="Only failed notifications can be retried")
    previous = {"status": notification.status.value}
    notification.status = NotificationStatus.PENDING
    notification.failure_reason = None
    _audit(db, http_request, admin, "RETRY_NOTIFICATION", "Notification", notification.id, previous, {"status": "PENDING"})
    db.commit()
    return {"id": notification.id, "status": "PENDING"}


@router.get("/ai-analyses")
def list_ai_analyses(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = db.query(AIRequestAnalysis).order_by(AIRequestAnalysis.created_at.desc()).all()
    return [
        {
            "id": row.id,
            "request_id": row.request_id,
            "urgency": row.urgency.value if row.urgency else None,
            "summary": row.summary,
            "is_duplicate": row.is_duplicate,
            "duplicate_request_id": row.duplicate_request_id,
            "duplicate_confidence": float(row.duplicate_confidence) if row.duplicate_confidence is not None else None,
            "ai_provider": row.ai_provider,
            "ai_model": row.ai_model,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/reports")
def reports(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    blood_group_distribution = [
        {"blood_group": getattr(blood_group, "value", str(blood_group)), "count": count}
        for blood_group, count in db.query(Donor.blood_group, func.count(Donor.id)).group_by(Donor.blood_group).all()
    ]
    request_status_distribution = [
        {"status": getattr(status, "value", str(status)), "count": count}
        for status, count in db.query(BloodRequest.status, func.count(BloodRequest.id)).group_by(BloodRequest.status).all()
    ]
    urgency_distribution = [
        {"urgency": getattr(urgency, "value", str(urgency)), "count": count}
        for urgency, count in db.query(BloodRequest.urgency, func.count(BloodRequest.id)).group_by(BloodRequest.urgency).all()
    ]
    month_rows = (
        db.query(func.to_char(User.created_at, "YYYY-MM"), func.count(User.id))
        .group_by(func.to_char(User.created_at, "YYYY-MM"))
        .order_by(func.to_char(User.created_at, "YYYY-MM"))
        .all()
    )
    hospital_activity = [
        {"hospital_id": hospital_id, "hospital_name": name, "request_count": count}
        for hospital_id, name, count in db.query(Hospital.id, Hospital.name, func.count(BloodRequest.id))
        .outerjoin(BloodRequest, BloodRequest.hospital_id == Hospital.id)
        .group_by(Hospital.id, Hospital.name)
        .order_by(func.count(BloodRequest.id).desc())
        .all()
    ]
    confirmed_donations = db.query(Donation).filter(Donation.status == DonationStatus.CONFIRMED).count()
    fulfilled = db.query(BloodRequest).filter(BloodRequest.status == RequestStatus.FULFILLED).count()
    total_requests = db.query(BloodRequest).count()
    return {
        "donor_blood_groups": blood_group_distribution,
        "request_statuses": request_status_distribution,
        "request_urgency": urgency_distribution,
        "hospital_activity": hospital_activity,
        "monthly_registrations": [
            {"month": month, "count": count} for month, count in month_rows
        ],
        "donation_statistics": {
            "total": db.query(Donation).count(),
            "confirmed": confirmed_donations,
            "scheduled": db.query(Donation).filter(Donation.status == DonationStatus.SCHEDULED).count(),
            "cancelled": db.query(Donation).filter(Donation.status == DonationStatus.CANCELLED).count(),
        },
        "fulfillment_rate": round((fulfilled / total_requests * 100), 2) if total_requests else 0,
    }


@router.get("/reports/export")
def export_users_csv(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "name", "email", "phone", "role", "is_active", "created_at"])
    for user in db.query(User).order_by(User.created_at.desc()).all():
        writer.writerow([user.id, user.name, user.email, user.phone or "", user.role.value, user.is_active, user.created_at.isoformat()])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=hemapulse-users.csv"},
    )


@router.get("/audit")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = db.query(AdminAuditLog)
    total = query.count()
    rows = query.order_by(AdminAuditLog.created_at.desc()).offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "id": row.id,
                "administrator_id": row.administrator_id,
                "administrator_email": row.administrator.email,
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "previous_values": row.previous_values,
                "new_values": row.new_values,
                "request_method": row.request_method,
                "request_path": row.request_path,
                "created_at": row.created_at,
            }
            for row in rows
        ],
    }
