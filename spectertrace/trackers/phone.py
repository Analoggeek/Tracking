"""Phone number analysis using Google's libphonenumber (phonenumbers)."""

from __future__ import annotations

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberType, carrier, geocoder, timezone

from spectertrace import config
from spectertrace.errors import InvalidTargetError

_LINE_TYPES = {
    PhoneNumberType.MOBILE: "Mobile",
    PhoneNumberType.FIXED_LINE: "Fixed line",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "Fixed line or mobile",
    PhoneNumberType.VOIP: "VoIP",
    PhoneNumberType.VOICEMAIL: "Voicemail",
    PhoneNumberType.PAGER: "Pager",
    PhoneNumberType.PERSONAL_NUMBER: "Personal number",
    PhoneNumberType.PREMIUM_RATE: "Premium rate",
    PhoneNumberType.SHARED_COST: "Shared cost",
    PhoneNumberType.TOLL_FREE: "Toll free",
    PhoneNumberType.UAN: "Universal access number",
    PhoneNumberType.UNKNOWN: "Unknown",
}


def lookup(number: str | None, *, region: str | None = None) -> dict:
    """Parse and describe a phone number; raises TrackerError subclasses."""
    raw = (number or "").strip()
    if not raw:
        raise InvalidTargetError(
            "Phone number is required (example: +919876543210 "
            f"or a local number for region {region or config.DEFAULT_PHONE_REGION})"
        )
    active_region = region or config.DEFAULT_PHONE_REGION
    try:
        parsed = phonenumbers.parse(raw, active_region)
    except NumberParseException as exc:
        raise InvalidTargetError(f"Could not parse '{raw}': {exc}") from exc

    parsed_timezone = timezone.time_zones_for_number(parsed)
    line_type = _LINE_TYPES.get(phonenumbers.number_type(parsed), "Unknown")

    return {
        "input": raw,
        "region": active_region,
        "location": geocoder.description_for_number(parsed, "en") or "N/A",
        "country": phonenumbers.region_code_for_number(parsed) or "N/A",
        "region_code": phonenumbers.region_code_for_number(parsed) or "N/A",
        "timezone": ", ".join(parsed_timezone) if parsed_timezone else "N/A",
        "carrier": carrier.name_for_number(parsed, "en") or "N/A",
        "valid": phonenumbers.is_valid_number(parsed),
        "possible": phonenumbers.is_possible_number(parsed),
        "line_type": line_type,
        "international": phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL
        ),
        "e164": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
        "national": phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.NATIONAL
        ),
        "mobile_format": phonenumbers.format_number_for_mobile_dialing(
            parsed, active_region, with_formatting=True
        )
        or "N/A",
        "country_code": parsed.country_code,
        "national_number": parsed.national_number,
    }
