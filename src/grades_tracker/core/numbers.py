"""Exact decimal numbers, so 84.625 never turns into 84.62499999."""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

from grades_tracker.core.errors import InvalidInput

ZERO = Decimal(0)
HUNDRED = Decimal(100)


def parse_number(value: object, field: str, minimum: Decimal, maximum: Decimal) -> Decimal:
    """Read a number a person typed. A comma works as a decimal point."""
    text = str(value).strip().replace(",", ".")
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise InvalidInput("not_a_number", field, value=text[:40]) from None
    if not number.is_finite():
        raise InvalidInput("not_a_number", field, value=text[:40])
    if not minimum <= number <= maximum:
        raise InvalidInput("out_of_range", field, min=minimum, max=maximum)
    return number.quantize(Decimal("0.01"), ROUND_HALF_UP)


def parse_optional(value: object, field: str, minimum: Decimal, maximum: Decimal) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    return parse_number(value, field, minimum, maximum)


def round_half_up(number: Decimal, decimals: int = 0) -> Decimal:
    return number.quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP)


def round_up(number: Decimal, decimals: int = 0) -> Decimal:
    return number.quantize(Decimal(1).scaleb(-decimals), ROUND_CEILING)


def show(number: Decimal) -> str:
    """The shortest way to write a number: 7 instead of 7.00, 1.5 instead of 1.50."""
    text = f"{number:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text
