from fastapi import APIRouter

from app.schemas import LeadRequest, ValidationResponse
from app.services.phone_validator import validate_phone

router = APIRouter()


@router.post("/webhook/lead", response_model=ValidationResponse)
async def handle_lead_webhook(lead: LeadRequest) -> ValidationResponse:
    return await validate_phone(lead)
