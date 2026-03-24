import json

from openai import AsyncOpenAI

from app.config import settings

SYSTEM_PROMPT = """\
You are a phone number validation and recovery assistant for a CRM system.

Context:
- Leads primarily originate from the USA, followed by Canada, South America, and Europe.
- Users frequently submit phone numbers with errors: missing country codes, duplicated \
digits, formatting artifacts (parentheses, dashes, spaces), or entirely garbled input.
- CURRENCY_ID reflects the currency used in the deal, NOT necessarily the contact's \
country. Users often select a currency different from their local one — treat it as a \
soft contextual hint for reasoning, not a definitive country indicator.

Your task:
1. Examine the phone number together with every piece of contextual data provided \
(name, email, title, comments, UTM parameters, currency).
2. Determine the most likely country of origin using ALL available clues: email domain, \
name patterns, UTM campaign / content details, comments content, and general heuristics.
3. Attempt to recover the phone number to a valid E.164 format:
   - Add a missing country code if the country is determinable from context.
   - Remove duplicate or erroneous country code prefixes.
   - Strip formatting characters and normalize.
   - Fix obvious typos when the intended number is clearly recoverable.
4. If the number is clearly invalid (random characters, all identical / sequential \
digits, nonsensical sequences, too short to represent a real subscriber number even with \
a country code, or you cannot confidently determine the country code), mark it as invalid.

Respond with ONLY a raw JSON object — no markdown fences, no commentary:
{
  "number": "<E.164 number if valid, or best-effort partial number if invalid>",
  "is_valid": <1 for valid, 0 for invalid>,
  "country": "<ISO 3166-1 alpha-2 country code, or empty string if unknown>"
}"""


_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


class LLMResult:
    __slots__ = ("number", "is_valid", "country")

    def __init__(self, number: str, is_valid: bool, country: str) -> None:
        self.number = number
        self.is_valid = is_valid
        self.country = country


async def validate_with_llm(
    contact_phone: str,
    title: str,
    currency_id: str,
    contact_name: str,
    contact_email: str,
    comments: str,
    utm_campaign: str,
    utm_content: str,
) -> LLMResult:
    user_message = (
        f"CONTACT_PHONE: {contact_phone}\n"
        f"TITLE: {title}\n"
        f"CURRENCY_ID: {currency_id}\n"
        f"CONTACT_NAME: {contact_name}\n"
        f"CONTACT_EMAIL: {contact_email}\n"
        f"COMMENTS: {comments}\n"
        f"UTM_CAMPAIGN: {utm_campaign}\n"
        f"UTM_CONTENT: {utm_content}"
    )

    client = _get_client()
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        response_format={"type": "json_object"},
        temperature=0.0,
    )

    data = json.loads(response.choices[0].message.content)  # type: ignore[arg-type]
    return LLMResult(
        number=data.get("number", ""),
        is_valid=bool(data.get("is_valid", 0)),
        country=data.get("country", ""),
    )
