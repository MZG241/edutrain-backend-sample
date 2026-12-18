import asyncio
import logging
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import UPLOADS_DIR, settings
from app.core.dependencies import require_staff
from app.db.session import get_db
from app.models.organization_profile import OrganizationProfile
from app.schemas.organization_profile import (
    OrganizationProfileResponse,
    OrganizationProfileUpdate,
)
from app.services.image_service import normalize_uploaded_image

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_staff)])
MAX_PROFILE_IMAGE_SIZE = 2 * 1024 * 1024


def _serialize(profile: OrganizationProfile | None) -> dict:
    filename = profile.logo_filename if profile else None
    signature_filename = profile.signature_filename if profile else None
    return {
        "id": profile.id if profile else None,
        "company_name": profile.company_name if profile else "EduTrain",
        "description": profile.description if profile else None,
        "address": profile.address if profile else None,
        "email": profile.email if profile else None,
        "phone": profile.phone if profile else None,
        "website": profile.website if profile else None,
        "registration_number": profile.registration_number if profile else None,
        "logo_url": (
            f"{settings.PUBLIC_BASE_URL.rstrip('/')}/uploads/{filename}"
            if filename
            else None
        ),
        "signature_url": (
            f"{settings.PUBLIC_BASE_URL.rstrip('/')}/uploads/{signature_filename}"
            if signature_filename
            else None
        ),
        "certificate_label": (
            profile.certificate_label if profile else "CERTIFICAT DE RÉUSSITE"
        ),
        "certificate_title": (
            profile.certificate_title if profile else "Certificat de formation"
        ),
        "certificate_intro": (
            profile.certificate_intro if profile else "Ce certificat est délivré à"
        ),
        "certificate_completion_text": (
            profile.certificate_completion_text
            if profile
            else "pour avoir suivi et validé la formation"
        ),
        "certificate_accent_color": (
            profile.certificate_accent_color if profile else "#df704b"
        ),
        "certificate_signatory_name": (
            profile.certificate_signatory_name if profile else None
        ),
        "certificate_logo_size": (
            profile.certificate_logo_size if profile else 68
        ),
        "updated_at": profile.updated_at if profile else None,
    }


@router.get("/", response_model=OrganizationProfileResponse)
async def get_organization_profile(
    db: AsyncSession = Depends(get_db),
):
    profile = await db.scalar(
        select(OrganizationProfile).order_by(OrganizationProfile.id).limit(1)
    )
    return _serialize(profile)


@router.put("/", response_model=OrganizationProfileResponse)
async def update_organization_profile(
    payload: OrganizationProfileUpdate,
    db: AsyncSession = Depends(get_db),
):
    values = payload.model_dump(exclude_unset=True)
    if "company_name" in values:
        values["company_name"] = values["company_name"].strip()
        if not values["company_name"]:
            raise HTTPException(422, "Le nom de l’entreprise est requis.")
    if values.get("email") is not None:
        values["email"] = str(values["email"])
    for field in (
        "certificate_label",
        "certificate_title",
        "certificate_intro",
        "certificate_completion_text",
        "certificate_signatory_name",
    ):
        if field in values and values[field] is not None:
            values[field] = values[field].strip()
            if not values[field]:
                raise HTTPException(422, f"{field} ne peut pas être vide.")

    profile = await db.scalar(
        select(OrganizationProfile).order_by(OrganizationProfile.id).limit(1)
    )
    if profile is None:
        profile = OrganizationProfile(**values)
        db.add(profile)
    else:
        for field, value in values.items():
            setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return _serialize(profile)


async def _save_profile_image(
    file: UploadFile,
    field_name: str,
    db: AsyncSession,
):
    contents = await file.read(MAX_PROFILE_IMAGE_SIZE + 1)
    await file.close()
    normalized_contents = normalize_uploaded_image(
        contents,
        file.content_type,
        MAX_PROFILE_IMAGE_SIZE,
    )

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(24)}.png"
    destination = UPLOADS_DIR / filename
    await asyncio.to_thread(destination.write_bytes, normalized_contents)

    profile = await db.scalar(
        select(OrganizationProfile).order_by(OrganizationProfile.id).limit(1)
    )
    if profile is None:
        profile = OrganizationProfile(company_name="EduTrain")
        db.add(profile)
    old_filename = getattr(profile, field_name)
    setattr(profile, field_name, filename)
    await db.commit()
    await db.refresh(profile)

    if old_filename and old_filename != filename and Path(old_filename).name == old_filename:
        old_path = UPLOADS_DIR / old_filename
        try:
            await asyncio.to_thread(old_path.unlink, missing_ok=True)
        except OSError:
            logger.warning("Could not remove a previous organization image file.")

    return _serialize(profile)


@router.post("/logo", response_model=OrganizationProfileResponse)
async def upload_organization_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    return await _save_profile_image(file, "logo_filename", db)


@router.post("/signature", response_model=OrganizationProfileResponse)
async def upload_organization_signature(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    return await _save_profile_image(file, "signature_filename", db)


@router.delete("/signature", response_model=OrganizationProfileResponse)
async def delete_organization_signature(
    db: AsyncSession = Depends(get_db),
):
    profile = await db.scalar(
        select(OrganizationProfile).order_by(OrganizationProfile.id).limit(1)
    )
    if profile is None or profile.signature_filename is None:
        return _serialize(profile)

    old_filename = profile.signature_filename
    profile.signature_filename = None
    await db.commit()
    await db.refresh(profile)

    if Path(old_filename).name == old_filename:
        old_path = UPLOADS_DIR / old_filename
        try:
            await asyncio.to_thread(old_path.unlink, missing_ok=True)
        except OSError:
            logger.warning("Could not remove the previous certificate signature file.")

    return _serialize(profile)
