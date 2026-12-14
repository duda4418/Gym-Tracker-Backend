from fastapi import APIRouter, Depends, File, Response, UploadFile

from app.api.dependencies import (
    get_current_user,
    get_membership_service,
    get_profile_service,
    get_qr_service,
    get_rest_day_service,
)
from app.schemas.users import (
    AuthenticatedUser,
    MembershipPaymentCreate,
    MembershipPaymentResponse,
    RestDaysResponse,
    RestWeekdaysUpdate,
)
from app.services.membership_service import MembershipService
from app.services.profile_service import ProfileService
from app.services.qr_service import QRService
from app.services.rest_day_service import RestDayService

qrcode_router = APIRouter(tags=["QR Codes"], dependencies=[Depends(get_current_user)])

@qrcode_router.post("/users/upload-qr")
@qrcode_router.put("/users/upload-qr")
async def upload_qrcode(
        file: UploadFile = File(...),
        current_user: AuthenticatedUser = Depends(get_current_user),
        qr_service: QRService = Depends(get_qr_service),
):
    return await qr_service.upload_qr(current_user.id, file)


@qrcode_router.get("/users/get-qr")
async def get_qrcode(
    current_user: AuthenticatedUser = Depends(get_current_user),
    qr_service: QRService = Depends(get_qr_service),
):
    return await qr_service.get_qr(current_user.id)


@qrcode_router.get("/users/qr-image")
async def get_qrcode_image(
    current_user: AuthenticatedUser = Depends(get_current_user),
    qr_service: QRService = Depends(get_qr_service),
):
    contents, content_type = await qr_service.get_qr_image(current_user.id)
    return Response(
        content=contents,
        media_type=content_type,
        headers={"Cache-Control": "private, no-store"},
    )


@qrcode_router.delete("/users/delete-qr")
async def delete_qrcode(
    current_user: AuthenticatedUser = Depends(get_current_user),
    qr_service: QRService = Depends(get_qr_service),
):
    return await qr_service.delete_qr(current_user.id)


@qrcode_router.post("/users/profile-picture")
@qrcode_router.put("/users/profile-picture")
async def upload_profile_picture(
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
    profile_service: ProfileService = Depends(get_profile_service),
):
    return await profile_service.upload_profile_picture(current_user.id, file)


@qrcode_router.get("/users/profile-picture")
async def get_profile_picture(
    current_user: AuthenticatedUser = Depends(get_current_user),
    profile_service: ProfileService = Depends(get_profile_service),
):
    contents, content_type = await profile_service.get_profile_picture(current_user.id)
    return Response(
        content=contents,
        media_type=content_type,
        headers={"Cache-Control": "private, no-store"},
    )


@qrcode_router.delete("/users/profile-picture")
async def delete_profile_picture(
    current_user: AuthenticatedUser = Depends(get_current_user),
    profile_service: ProfileService = Depends(get_profile_service),
):
    return await profile_service.delete_profile_picture(current_user.id)


@qrcode_router.get("/users/rest-days", response_model=RestDaysResponse)
async def get_rest_days(
    current_user: AuthenticatedUser = Depends(get_current_user),
    rest_day_service: RestDayService = Depends(get_rest_day_service),
):
    return await rest_day_service.get_rest_days(current_user.id)


@qrcode_router.put("/users/rest-days/{rest_date}", status_code=204)
async def add_rest_day(
    rest_date: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    rest_day_service: RestDayService = Depends(get_rest_day_service),
):
    await rest_day_service.add_rest_date(current_user.id, rest_date)
    return Response(status_code=204)


@qrcode_router.delete("/users/rest-days/{rest_date}", status_code=204)
async def remove_rest_day(
    rest_date: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    rest_day_service: RestDayService = Depends(get_rest_day_service),
):
    await rest_day_service.remove_rest_date(current_user.id, rest_date)
    return Response(status_code=204)


@qrcode_router.put("/users/rest-weekdays", response_model=RestDaysResponse)
async def set_rest_weekdays(
    data: RestWeekdaysUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    rest_day_service: RestDayService = Depends(get_rest_day_service),
):
    return await rest_day_service.set_rest_weekdays(current_user.id, data.weekdays)


@qrcode_router.get("/users/membership", response_model=MembershipPaymentResponse | None)
async def get_membership_payment(
    current_user: AuthenticatedUser = Depends(get_current_user),
    membership_service: MembershipService = Depends(get_membership_service),
):
    return await membership_service.get_membership(current_user.id)


@qrcode_router.post("/users/membership", response_model=MembershipPaymentResponse, status_code=201)
async def log_membership_payment(
    data: MembershipPaymentCreate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    membership_service: MembershipService = Depends(get_membership_service),
):
    return await membership_service.log_payment(current_user.id, data.paid_at)


@qrcode_router.delete("/users/membership", status_code=204)
async def delete_membership_payment(
    current_user: AuthenticatedUser = Depends(get_current_user),
    membership_service: MembershipService = Depends(get_membership_service),
):
    await membership_service.delete_latest_payment(current_user.id)
    return Response(status_code=204)
