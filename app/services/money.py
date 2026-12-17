"""Денежные вычисления: приведение сумм к формату хранения (2 знака)."""

from decimal import ROUND_HALF_UP, Decimal

MONEY_QUANT = Decimal("0.01")


def to_money(value: float | Decimal | int | str) -> Decimal:
    """Привести число к денежному виду (2 знака, округление HALF_UP)."""
    return Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
