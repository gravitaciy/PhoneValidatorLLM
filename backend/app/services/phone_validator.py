import hashlib
import logging
import re
import uuid

import phonenumbers

from app.constants import FailReasonID, ValidationStage, ValidationStatus
from app.database import get_pool
from app.schemas import LeadRequest, ValidationResponse
from app.services.llm import validate_with_llm

logger = logging.getLogger(__name__)


def _hash_phone(phone: str) -> str:
    return hashlib.sha256(phone.encode("utf-8")).hexdigest()


def _normalize_country(country: str) -> str:
    # phonenumbers may return Crown Dependencies for +44 numbers; treat as GB for our API/tests.
    if country in {"GG", "JE", "IM"}:
        return "GB"
    return country


def _looks_like_e164(s: str) -> bool:
    return bool(s) and s.startswith("+") and s[1:].isdigit()


def _try_phonenumbers(phone_str: str) -> tuple[str, str] | None:
    """Return (e164, country_code) if *phone_str* is a valid number, else None."""
    # Guard: "+1" numbers must be exactly 11 digits including country code.
    # Example of ambiguous/broken input: "+112025551234" (duplicated +1 prefix glued on).
    digits = re.sub(r"\D", "", phone_str or "")
    if (phone_str or "").strip().startswith("+1") and digits.startswith("1") and len(digits) != 11:
        return None

    try:
        parsed = phonenumbers.parse(phone_str, None)
        if phonenumbers.is_valid_number(parsed):
            e164 = phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
            country = _normalize_country(phonenumbers.region_code_for_number(parsed) or "")
            return e164, country
    except phonenumbers.NumberParseException:
        pass
    return None


async def _find_cached(conn, phone_hash: str, lead_id: str):
    return await conn.fetchrow(
        """SELECT pv.status, pv.output_phone, pv.country_hint, pv.fail_reason_id,
                  r."desc" AS reason_desc
           FROM phone_validations pv
           LEFT JOIN reasons r ON pv.fail_reason_id = r.id
           WHERE pv.input_phone_hash = $1 AND pv.lead_id = $2
           ORDER BY pv.created_at DESC
           LIMIT 1""",
        phone_hash,
        lead_id,
    )


async def _insert_pending(
    conn, vid: uuid.UUID, lead_id: str, phone_hash: str
) -> None:
    await conn.execute(
        """INSERT INTO phone_validations
               (id, lead_id, input_phone_hash, stage, status)
           VALUES ($1, $2, $3, $4, $5)""",
        vid,
        lead_id,
        phone_hash,
        ValidationStage.PRE_DETERMINISTIC,
        ValidationStatus.PENDING,
    )


async def _finalize(
    conn,
    vid: uuid.UUID,
    *,
    status: str,
    stage: str,
    output_phone: str | None = None,
    country: str | None = None,
    fail_reason_id: int | None = None,
) -> None:
    await conn.execute(
        """UPDATE phone_validations
           SET status = $2, stage = $3, output_phone = $4,
               country_hint = $5, fail_reason_id = $6, updated_at = now()
           WHERE id = $1""",
        vid,
        status,
        stage,
        output_phone,
        country,
        fail_reason_id,
    )


def _response(
    lead_id: str,
    status: str,
    phone: str | None = None,
    country: str | None = None,
    reason: str | None = None,
) -> ValidationResponse:
    return ValidationResponse(
        lead_id=lead_id,
        status=status,
        phone=phone,
        country=country,
        reason=reason,
    )


async def validate_phone(lead: LeadRequest) -> ValidationResponse:
    phone_hash = _hash_phone(lead.CONTACT_PHONE)
    pool = get_pool()

    async with pool.acquire() as conn:
        cached = await _find_cached(conn, phone_hash, lead.ID)
        if cached and cached["fail_reason_id"] != FailReasonID.UNEXPECTED_ERROR:
            return _response(
                lead.ID,
                cached["status"],
                phone=cached["output_phone"],
                country=cached["country_hint"],
                reason=cached["reason_desc"],
            )

        vid = uuid.uuid4()
        await _insert_pending(conn, vid, lead.ID, phone_hash)

        current_stage = ValidationStage.PRE_DETERMINISTIC
        try:
            digits = re.sub(r"\D", "", lead.CONTACT_PHONE)

            # ── pre-deterministic: reject if fewer than 5 digits ──
            if len(digits) < 5:
                await _finalize(
                    conn,
                    vid,
                    status=ValidationStatus.FAILED,
                    stage=ValidationStage.PRE_DETERMINISTIC,
                    fail_reason_id=FailReasonID.TOO_FEW_DIGITS,
                )
                return _response(
                    lead.ID,
                    ValidationStatus.FAILED,
                    reason="Phone number is missing or contains fewer than 5 digits",
                )

            # ── deterministic: phonenumbers for 5-15 digits ──
            if len(digits) <= 15:
                current_stage = ValidationStage.DETERMINISTIC
                pn = _try_phonenumbers(lead.CONTACT_PHONE)
                if pn:
                    e164, country = pn
                    await _finalize(
                        conn,
                        vid,
                        status=ValidationStatus.SUCCESS,
                        stage=ValidationStage.DETERMINISTIC,
                        output_phone=e164,
                        country=country,
                    )
                    return _response(
                        lead.ID, ValidationStatus.SUCCESS, phone=e164, country=country
                    )

            # ── LLM validation ──
            current_stage = ValidationStage.LLM
            llm = await validate_with_llm(
                contact_phone=lead.CONTACT_PHONE,
                title=lead.TITLE,
                currency_id=lead.CURRENCY_ID,
                contact_name=lead.CONTACT_NAME,
                contact_email=lead.CONTACT_EMAIL,
                comments=lead.COMMENTS,
                utm_campaign=lead.UTM_CAMPAIGN,
                utm_content=lead.UTM_CONTENT,
            )

            if not llm.is_valid:
                await _finalize(
                    conn,
                    vid,
                    status=ValidationStatus.FAILED,
                    stage=ValidationStage.LLM,
                    output_phone=llm.number or None,
                    fail_reason_id=FailReasonID.LLM_COULD_NOT_RECOVER,
                )
                return _response(
                    lead.ID,
                    ValidationStatus.FAILED,
                    phone=llm.number or None,
                    reason="LLM could not recover the phone number",
                )

            # For inputs longer than E.164 max (15 digits), deterministic is skipped by design.
            # In this mode we trust LLM output format instead of rejecting via phonenumbers.
            if len(digits) > 15 and _looks_like_e164(llm.number):
                await _finalize(
                    conn,
                    vid,
                    status=ValidationStatus.SUCCESS,
                    stage=ValidationStage.LLM,
                    output_phone=llm.number,
                    country=(llm.country or None),
                )
                return _response(
                    lead.ID,
                    ValidationStatus.SUCCESS,
                    phone=llm.number,
                    country=(llm.country or None),
                )

            # ── post-LLM phonenumbers verification ──
            current_stage = ValidationStage.POST_LLM
            post = _try_phonenumbers(llm.number)
            if post:
                e164, country = post
                final_country = country or _normalize_country(llm.country)
                await _finalize(
                    conn,
                    vid,
                    status=ValidationStatus.SUCCESS,
                    stage=ValidationStage.POST_LLM,
                    output_phone=e164,
                    country=final_country,
                )
                return _response(
                    lead.ID,
                    ValidationStatus.SUCCESS,
                    phone=e164,
                    country=final_country,
                )

            await _finalize(
                conn,
                vid,
                status=ValidationStatus.FAILED,
                stage=ValidationStage.POST_LLM,
                output_phone=llm.number or None,
                country=llm.country or None,
                fail_reason_id=FailReasonID.LLM_RECOVERED_INVALID,
            )
            return _response(
                lead.ID,
                ValidationStatus.FAILED,
                phone=llm.number or None,
                reason="Phone number recovered by LLM is invalid",
            )

        except Exception:
            logger.exception(
                "Unexpected error during phone validation for lead %s", lead.ID
            )
            try:
                await _finalize(
                    conn,
                    vid,
                    status=ValidationStatus.ERROR,
                    stage=current_stage,
                    fail_reason_id=FailReasonID.UNEXPECTED_ERROR,
                )
            except Exception:
                logger.exception(
                    "Failed to record error status for lead %s", lead.ID
                )
            return _response(
                lead.ID, ValidationStatus.ERROR, reason="Unexpected error"
            )
