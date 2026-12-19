"""Whole commercial units plus an optional fixed-point remainder of one millionth."""
from decimal import Decimal
from .resolution import integer, require

SCALE = 1_000_000
DIVISIBLE = {"kg": "mg", "liter": "microliter", "m2": "mm2", "m": "micrometer",
             "g": "microgram", "m3": "milliliter"}


def amount(line):
    whole = integer(line["count"])
    part = integer(line.get("micros", 0), 0, SCALE - 1)
    total = whole * SCALE + part
    require(total > 0, "positive quantity required")
    return total


def put(line, total):
    require(type(total) is int and total > 0, "positive integer subunits required")
    whole, part = divmod(total, SCALE)
    line["count"] = integer(whole)
    if part:
        line["micros"] = part
    else:
        line.pop("micros", None)
    return line


def validate(line, record):
    total = amount(line)
    if total % SCALE:
        data = record["data"]
        unit = data.get("sale_unit", data.get("profile", {}).get("unit"))
        require(record["kind"] == "material" and unit in DIVISIBLE, "indivisible sale unit")
    return total


def from_source(value):
    require(type(value) in (int, Decimal), "exact decimal quantity required")
    numerator, denominator = Decimal(value).as_integer_ratio()
    total, remainder = divmod(numerator * SCALE, denominator)
    require(remainder == 0, "quantity exceeds fixed-point precision")
    return put({}, total)
