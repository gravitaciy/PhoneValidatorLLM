from pydantic import BaseModel


class LeadRequest(BaseModel):
    ID: str
    TITLE: str = ""
    STAGE_ID: str = ""
    CURRENCY_ID: str = ""
    CONTACT_ID: str = ""
    CONTACT_NAME: str = ""
    CONTACT_EMAIL: str = ""
    CONTACT_PHONE: str = ""
    SOURCE_ID: str = ""
    COMMENTS: str = ""
    UTM_SOURCE: str = ""
    UTM_MEDIUM: str = ""
    UTM_CAMPAIGN: str = ""
    UTM_CONTENT: str = ""
    DATE_CREATE: str = ""


class ValidationResponse(BaseModel):
    lead_id: str
    status: str
    phone: str | None = None
    country: str | None = None
    reason: str | None = None


class DailyCount(BaseModel):
    date: str
    count: int


class LeadsOverTimeResponse(BaseModel):
    total: int
    daily: list[DailyCount]


class DistributionItem(BaseModel):
    label: str
    total: int
    percentage: float


class DistributionResponse(BaseModel):
    items: list[DistributionItem]


class ReasonDistributionItem(BaseModel):
    reason_id: int
    description: str
    total: int
    percentage: float


class ReasonDistributionResponse(BaseModel):
    items: list[ReasonDistributionItem]
