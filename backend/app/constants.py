from enum import StrEnum


class ValidationStatus(StrEnum):
    PENDING = "pending"
    FAILED = "failed"
    SUCCESS = "success"
    ERROR = "error"


class ValidationStage(StrEnum):
    PRE_DETERMINISTIC = "pre_deterministic"
    DETERMINISTIC = "deterministic"
    LLM = "llm"
    POST_LLM = "post_llm"


class FailReasonID:
    UNEXPECTED_ERROR = 1
    TOO_FEW_DIGITS = 2
    LLM_COULD_NOT_RECOVER = 3
    LLM_RECOVERED_INVALID = 4


FAIL_REASONS: dict[int, str] = {
    FailReasonID.UNEXPECTED_ERROR: "Unexpected error",
    FailReasonID.TOO_FEW_DIGITS: "Phone number is missing or contains fewer than 5 digits",
    FailReasonID.LLM_COULD_NOT_RECOVER: "LLM could not recover the phone number",
    FailReasonID.LLM_RECOVERED_INVALID: "Phone number recovered by LLM is invalid",
}
