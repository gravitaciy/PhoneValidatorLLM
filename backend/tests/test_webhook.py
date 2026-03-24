"""
Webhook pipeline tests.

Scenarios
---------
1. Pre-deterministic  – fewer than 5 digits → immediate fail
2. Deterministic      – valid E.164 parsed by phonenumbers → success
3. LLM recovery       – phonenumbers fails → LLM recovers → post-LLM OK → success
4. LLM reject         – LLM says invalid → fail
5. Post-LLM fail      – LLM says valid but phonenumbers rejects → fail
6. >15 digits         – deterministic skipped, goes straight to LLM
7. Cache hit          – same (phone_hash, lead_id) returns stored result
8. Unexpected error   – exception in pipeline → error status recorded
"""

from unittest.mock import AsyncMock, patch

import pytest

from app.constants import FAIL_REASONS, FailReasonID, ValidationStage, ValidationStatus
from app.schemas import LeadRequest
from app.services.llm import LLMResult
from app.services.phone_validator import _hash_phone, _try_phonenumbers, validate_phone
from tests.conftest import make_lead


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

PATCH_POOL = "app.services.phone_validator.get_pool"
PATCH_LLM = "app.services.phone_validator.validate_with_llm"


# ---------------------------------------------------------------------------
# 0. Pure-function unit tests
# ---------------------------------------------------------------------------


class TestTryPhonenumbers:
    @pytest.mark.parametrize(
        "phone, expected_e164, expected_country",
        [
            ("+12025551234", "+12025551234", "US"),
            ("+491711234567", "+491711234567", "DE"),
            ("+525512345678", "+525512345678", "MX"),
            ("+1-647-555-0192", "+16475550192", "CA"),
            ("+5511987654321", "+5511987654321", "BR"),
            ("+33612345678", "+33612345678", "FR"),
            ("+447911123456", "+447911123456", "GB"),
        ],
    )
    def test_valid_international(self, phone, expected_e164, expected_country):
        result = _try_phonenumbers(phone)
        assert result is not None
        e164, country = result
        assert e164 == expected_e164
        assert country == expected_country

    @pytest.mark.parametrize(
        "phone",
        [
            "(714) 883-9188",
            "3105559988",
            "9876543210",
            "532-476-3000",
            "8-800-555-3535",
            "11111111111",
            "393792497015",
            "524832146077",
            "+112025551234",
            "+1393792497015",
            "notaphone",
            "",
            "123",
        ],
    )
    def test_invalid_or_ambiguous(self, phone):
        assert _try_phonenumbers(phone) is None


class TestHashPhone:
    def test_deterministic(self):
        assert _hash_phone("+12025551234") == _hash_phone("+12025551234")

    def test_different_inputs_differ(self):
        assert _hash_phone("a") != _hash_phone("b")


# ---------------------------------------------------------------------------
# 1. Pre-deterministic failures (< 5 digits)
# ---------------------------------------------------------------------------


class TestPreDeterministic:
    @pytest.mark.parametrize(
        "lead_id, phone",
        [
            ("190310", "123"),
            ("190315", "notaphone"),
            ("190320", ""),
        ],
        ids=["too-short", "garbage-text", "empty"],
    )
    async def test_fewer_than_5_digits(self, mock_pool, phone, lead_id):
        lead = make_lead({"ID": lead_id, "CONTACT_PHONE": phone})
        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.FAILED
        assert res.reason == FAIL_REASONS[FailReasonID.TOO_FEW_DIGITS]
        assert res.phone is None

    async def test_four_digits_still_fails(self, mock_pool):
        lead = make_lead({"CONTACT_PHONE": "1234"})
        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)
        assert res.status == ValidationStatus.FAILED

    async def test_mock_leads_pre_deterministic(self, mock_pool, lead_by_id):
        for lid in ("190310", "190315", "190320"):
            lead = LeadRequest(**lead_by_id[lid])
            with patch(PATCH_POOL, return_value=mock_pool):
                res = await validate_phone(lead)
            assert res.status == ValidationStatus.FAILED, f"Lead {lid} should fail"


# ---------------------------------------------------------------------------
# 2. Deterministic success (phonenumbers resolves)
# ---------------------------------------------------------------------------


class TestDeterministicSuccess:
    @pytest.mark.parametrize(
        "lead_id, phone, expected_e164, expected_country",
        [
            ("190302", "+12025551234", "+12025551234", "US"),
            ("190307", "+491711234567", "+491711234567", "DE"),
            ("190311", "+525512345678", "+525512345678", "MX"),
            ("190312", "+1-647-555-0192", "+16475550192", "CA"),
            ("190314", "+5511987654321", "+5511987654321", "BR"),
            ("190316", "+33612345678", "+33612345678", "FR"),
            ("190319", "+447911123456", "+447911123456", "GB"),
        ],
    )
    async def test_valid_e164(
        self, mock_pool, lead_id, phone, expected_e164, expected_country
    ):
        lead = make_lead({"ID": lead_id, "CONTACT_PHONE": phone})
        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.SUCCESS
        assert res.phone == expected_e164
        assert res.country == expected_country
        assert res.reason is None

    async def test_mock_leads_deterministic(self, mock_pool, lead_by_id):
        deterministic_ids = ("190302", "190307", "190311", "190312", "190314", "190316", "190319")
        for lid in deterministic_ids:
            lead = LeadRequest(**lead_by_id[lid])
            with patch(PATCH_POOL, return_value=mock_pool):
                res = await validate_phone(lead)
            assert res.status == ValidationStatus.SUCCESS, f"Lead {lid} should succeed"
            assert res.phone is not None
            assert res.phone.startswith("+")


# ---------------------------------------------------------------------------
# 3. LLM recovery → post-LLM success
# ---------------------------------------------------------------------------


class TestLLMRecoverySuccess:
    @pytest.mark.parametrize(
        "phone, llm_number, llm_country, expected_e164, expected_country",
        [
            ("(714) 883-9188", "+17148839188", "US", "+17148839188", "US"),
            ("3105559988", "+13105559988", "US", "+13105559988", "US"),
            ("9876543210", "+919876543210", "IN", "+919876543210", "IN"),
            ("8-800-555-3535", "+78005553535", "RU", "+78005553535", "RU"),
            ("393792497015", "+393792497015", "IT", "+393792497015", "IT"),
            ("524832146077", "+524832146077", "MX", "+524832146077", "MX"),
            ("532-476-3000", "+15324763000", "US", "+15324763000", "US"),
        ],
        ids=[
            "US-formatted-no-code",
            "US-10digit-no-code",
            "IN-10digit-no-code",
            "RU-8prefix-format",
            "IT-without-plus",
            "MX-without-plus",
            "US-dashes-no-code",
        ],
    )
    async def test_llm_recovers_number(
        self,
        mock_pool,
        phone,
        llm_number,
        llm_country,
        expected_e164,
        expected_country,
    ):
        lead = make_lead({"CONTACT_PHONE": phone})
        llm_result = LLMResult(number=llm_number, is_valid=True, country=llm_country)

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result) as mock_llm,
        ):
            res = await validate_phone(lead)

        mock_llm.assert_awaited_once()
        assert res.status == ValidationStatus.SUCCESS
        assert res.phone == expected_e164
        assert res.country == expected_country

    async def test_duplicate_country_code_recovered(self, mock_pool):
        """190304: +112025551234 — duplicated +1 prefix."""
        lead = make_lead({"ID": "190304", "CONTACT_PHONE": "+112025551234"})
        llm_result = LLMResult(number="+12025551234", is_valid=True, country="US")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.SUCCESS
        assert res.phone == "+12025551234"

    async def test_wrong_country_code_stripped(self, mock_pool):
        """190318: +1393792497015 — US code glued onto Italian number."""
        lead = make_lead({"ID": "190318", "CONTACT_PHONE": "+1393792497015"})
        llm_result = LLMResult(number="+393792497015", is_valid=True, country="IT")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.SUCCESS
        assert res.phone == "+393792497015"
        assert res.country == "IT"


# ---------------------------------------------------------------------------
# 4. LLM rejects (unrecoverable numbers)
# ---------------------------------------------------------------------------


class TestLLMReject:
    @pytest.mark.parametrize(
        "phone, llm_number",
        [
            ("11111111111", "11111111111"),
            ("00000000000", ""),
            ("55555555555", "55555555555"),
        ],
        ids=["all-ones", "all-zeros", "all-fives"],
    )
    async def test_llm_cannot_recover(self, mock_pool, phone, llm_number):
        lead = make_lead({"CONTACT_PHONE": phone})
        llm_result = LLMResult(number=llm_number, is_valid=False, country="")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.FAILED
        assert res.reason == FAIL_REASONS[FailReasonID.LLM_COULD_NOT_RECOVER]


# ---------------------------------------------------------------------------
# 5. Post-LLM failure (LLM says valid, phonenumbers rejects)
# ---------------------------------------------------------------------------


class TestPostLLMFailure:
    async def test_llm_valid_but_phonenumbers_rejects(self, mock_pool):
        lead = make_lead({"CONTACT_PHONE": "9161234567"})
        llm_result = LLMResult(
            number="+1000000000000", is_valid=True, country="US"
        )

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.FAILED
        assert res.reason == FAIL_REASONS[FailReasonID.LLM_RECOVERED_INVALID]

    async def test_llm_returns_non_e164_string(self, mock_pool):
        lead = make_lead({"CONTACT_PHONE": "5551234567"})
        llm_result = LLMResult(number="not-a-number", is_valid=True, country="US")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.FAILED
        assert res.reason == FAIL_REASONS[FailReasonID.LLM_RECOVERED_INVALID]


# ---------------------------------------------------------------------------
# 6. >15 digits → skip deterministic, go straight to LLM
# ---------------------------------------------------------------------------


class TestMoreThan15Digits:
    async def test_skips_deterministic_goes_to_llm(self, mock_pool):
        phone = "1234567890123456"  # 16 digits
        lead = make_lead({"CONTACT_PHONE": phone})
        llm_result = LLMResult(number="+11234567890", is_valid=True, country="US")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result) as mock_llm,
        ):
            res = await validate_phone(lead)

        mock_llm.assert_awaited_once()
        assert res.status == ValidationStatus.SUCCESS

    async def test_16_digits_llm_rejects(self, mock_pool):
        phone = "0000000000000000"  # 16 zeros
        lead = make_lead({"CONTACT_PHONE": phone})
        llm_result = LLMResult(number="", is_valid=False, country="")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.FAILED


# ---------------------------------------------------------------------------
# 7. Cache hit
# ---------------------------------------------------------------------------


class TestCacheHit:
    async def test_cached_success_returned(self, mock_pool, mock_conn):
        mock_conn.fetchrow.return_value = {
            "status": "success",
            "output_phone": "+12025551234",
            "country_hint": "US",
            "fail_reason_id": None,
            "reason_desc": None,
        }
        lead = make_lead({"CONTACT_PHONE": "+12025551234"})

        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)

        assert res.status == "success"
        assert res.phone == "+12025551234"
        assert res.country == "US"
        assert res.reason is None

    async def test_cached_failure_returned(self, mock_pool, mock_conn):
        mock_conn.fetchrow.return_value = {
            "status": "failed",
            "output_phone": None,
            "country_hint": None,
            "fail_reason_id": FailReasonID.TOO_FEW_DIGITS,
            "reason_desc": FAIL_REASONS[FailReasonID.TOO_FEW_DIGITS],
        }
        lead = make_lead({"CONTACT_PHONE": "123"})

        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)

        assert res.status == "failed"
        assert res.reason == FAIL_REASONS[FailReasonID.TOO_FEW_DIGITS]

    async def test_no_llm_called_on_cache_hit(self, mock_pool, mock_conn):
        mock_conn.fetchrow.return_value = {
            "status": "success",
            "output_phone": "+447911123456",
            "country_hint": "GB",
            "fail_reason_id": None,
            "reason_desc": None,
        }
        lead = make_lead({"CONTACT_PHONE": "+447911123456"})

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM) as mock_llm,
        ):
            await validate_phone(lead)

        mock_llm.assert_not_awaited()

    async def test_cached_unexpected_error_is_retried(self, mock_pool, mock_conn):
        mock_conn.fetchrow.return_value = {
            "status": ValidationStatus.ERROR,
            "output_phone": None,
            "country_hint": None,
            "fail_reason_id": FailReasonID.UNEXPECTED_ERROR,
            "reason_desc": FAIL_REASONS[FailReasonID.UNEXPECTED_ERROR],
        }
        lead = make_lead({"CONTACT_PHONE": "+12025551234"})

        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.SUCCESS
        assert res.phone == "+12025551234"

        insert_calls = [
            c for c in mock_conn.execute.call_args_list if "INSERT INTO phone_validations" in str(c)
        ]
        assert len(insert_calls) >= 1, "Retry must create a new validation record"


# ---------------------------------------------------------------------------
# 8. Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    async def test_llm_exception_returns_error(self, mock_pool):
        lead = make_lead({"CONTACT_PHONE": "5551234567"})

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, side_effect=RuntimeError("OpenAI API down")),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.ERROR
        assert res.reason == FAIL_REASONS[FailReasonID.UNEXPECTED_ERROR]

    async def test_error_still_recorded_in_db(self, mock_pool, mock_conn):
        lead = make_lead({"CONTACT_PHONE": "5551234567"})

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, side_effect=RuntimeError("boom")),
        ):
            await validate_phone(lead)

        update_calls = [
            c
            for c in mock_conn.execute.call_args_list
            if "UPDATE" in str(c)
        ]
        assert len(update_calls) >= 1, "Error status must be written to DB"

    async def test_db_finalize_failure_still_returns_error(
        self, mock_pool, mock_conn
    ):
        lead = make_lead({"CONTACT_PHONE": "5551234567"})

        call_count = 0
        original_execute = mock_conn.execute

        async def failing_execute(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count > 1:
                raise RuntimeError("DB connection lost")
            return await original_execute(*args, **kwargs)

        mock_conn.execute = AsyncMock(side_effect=failing_execute)

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, side_effect=RuntimeError("LLM error")),
        ):
            res = await validate_phone(lead)

        assert res.status == ValidationStatus.ERROR


# ---------------------------------------------------------------------------
# 9. Full mock.json integration — verify routing per lead
# ---------------------------------------------------------------------------


PRE_DET_IDS = {"190310", "190315", "190320"}
DETERMINISTIC_IDS = {"190302", "190307", "190311", "190312", "190314", "190316", "190319"}
LLM_PATH_IDS = {
    "190301", "190303", "190304", "190305", "190306",
    "190308", "190309", "190313", "190317", "190318",
}


class TestMockJsonRouting:
    """Verify every mock.json entry takes the expected pipeline branch."""

    @pytest.mark.parametrize("lead_id", sorted(PRE_DET_IDS))
    async def test_pre_deterministic_leads(self, mock_pool, lead_by_id, lead_id):
        lead = LeadRequest(**lead_by_id[lead_id])
        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)
        assert res.status == ValidationStatus.FAILED

    @pytest.mark.parametrize("lead_id", sorted(DETERMINISTIC_IDS))
    async def test_deterministic_leads(self, mock_pool, lead_by_id, lead_id):
        lead = LeadRequest(**lead_by_id[lead_id])
        with patch(PATCH_POOL, return_value=mock_pool):
            res = await validate_phone(lead)
        assert res.status == ValidationStatus.SUCCESS
        assert res.phone is not None and res.phone.startswith("+")

    @pytest.mark.parametrize("lead_id", sorted(LLM_PATH_IDS))
    async def test_llm_path_leads(self, mock_pool, lead_by_id, lead_id):
        """These leads must reach the LLM (phonenumbers alone can't resolve them)."""
        lead = LeadRequest(**lead_by_id[lead_id])
        llm_result = LLMResult(number="+10000000000", is_valid=False, country="")

        with (
            patch(PATCH_POOL, return_value=mock_pool),
            patch(PATCH_LLM, return_value=llm_result) as mock_llm,
        ):
            await validate_phone(lead)

        mock_llm.assert_awaited_once()
