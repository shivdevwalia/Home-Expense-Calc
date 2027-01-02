"""Guess the reads a question needs, so the server does them before the first model call.

Each guessed read saves one model round trip. A wrong guess is harmless: the model keeps its tools.
No guess at all means the ordinary workflow, so every rule here gives up when it is unsure.
"""

import re
from datetime import date
from decimal import Decimal

MONTHS = (
    "january february march april may june july august september october november december"
).split()
MONTH = (
    r"(?:this|current|last|previous) month|(?:" + "|".join(MONTHS) + r")(?: 20\d\d)?|20\d\d-\d\d"
)
NUMBERS = "zero one two three four five six seven eight nine ten".split()
# Periods these rules cannot resolve.
UNSURE_PERIOD = re.compile(
    r"\b(?:years?|yearly|annual|quarters?|weeks?|yesterday|months|since|ago|averages?|trends?"
    r"|ever|history|before|until|till|next|every|each|all time|20\d\d|\d+/\d+)\b"
)
# "Meera may be late" names no month.
VERB = re.compile(r"(?<!\bin )(?<!\bfor )(?<!\bduring )\b(?:may|march)\b")
REFERS_BACK = re.compile(
    r"\b(?:those|these|that|same|earlier|again|it|them|other|former|latter|there|instead)\b"
)
STAFF = re.compile(r"\b(?:absent|absences?|attendance|staff|salary|salaries|advances?|maids?)\b")
UNPAID = re.compile(r"\b(?:unpaid|bills?|dues?|owed?|owing|outstanding)\b")
SPENDING = re.compile(r"\b(?:spend|spent|spending|expenses?|expenditure)\b")
COMPARE = re.compile(
    r"\b(?:compare|compared|comparison|versus|vs|than|difference|increased?|decreased?|changed?)\b"
)
IN_MONTH = rf"(?: (?:in |for |during )?(?P<month>{MONTH}))?"
DIRECT_TOTAL = re.compile(
    rf"(?:how much|what) (?:did|have|has) (?:i|we) (?:spend|spent)(?: in total)?{IN_MONTH}"
)
DIRECT_UNPAID = re.compile(
    r"(?:(?:which|what) (?:bills|dues) are (?:still )?(?:unpaid|due|outstanding|pending)"
    r"|(?:show|list)(?: me)?(?: my| the| all)* unpaid bills)"
)
DIRECT_ABSENT = re.compile(
    r"who (?:was|is|has been) absent (?:for )?more than "
    rf"(?P<count>\d\d?|once|twice|{'|'.join(NUMBERS)})(?: days?| times?)?{IN_MONTH}"
)


def _normal(text):
    return " ".join(re.sub(r"[^\w\s/-]", " ", text.casefold()).split())


def _month(words, current: date):
    """The latest such month that is not in the future."""
    previous = date(current.year - (current.month == 1), (current.month - 2) % 12 + 1, 1)
    if words in {"this month", "current month"}:
        return current
    if words in {"last month", "previous month"}:
        return previous
    if words[0] == "2":
        year, number = map(int, words.split("-"))
        return date(year, number, 1) if 1 <= number <= 12 else None
    name, _, year = words.partition(" ")
    number = MONTHS.index(name) + 1
    return date(int(year) if year else current.year - (number > current.month), number, 1)


def _names(text, catalog):
    """(household help roles, other category and item names) written in the text."""
    roles, items = [], []
    for category in catalog:
        for name in [category["name"], *(x["name"] for x in category["subcategories"])]:
            if re.search(rf"\b{re.escape(_normal(name))}\b", text):
                (roles if category["name"] == "Household Help" else items).append(name)
    return roles, items


def plan_reads(question: str, current: date, catalog, *, followup=False) -> list[dict]:
    """read_household arguments that together cover the question, or nothing when unsure."""
    text = _normal(question)
    named = re.findall(rf"\b(?:{MONTH})\b", text)
    if (
        len(text) > 400
        or VERB.search(text)
        or UNSURE_PERIOD.search(re.sub(rf"\b(?:{MONTH})\b", " ", text))
    ):
        return []
    # A follow-up may mean the people or month of an earlier message: leave that to the model.
    if followup and REFERS_BACK.search(text):
        return []
    months = {_month(words, current) for words in named}
    if len(months) > 2 or None in months:
        return []
    roles, items = _names(text, catalog)
    staff = bool(STAFF.search(text) or roles)
    spending = bool(SPENDING.search(text) or items)
    unpaid = bool(UNPAID.search(text))
    if followup and (staff or spending) and not months:
        return []
    compare = spending and len(months) == 2 and COMPARE.search(text)
    months = sorted(months) or [current]
    reads = []
    if compare:
        reads.append({"operation": "compare", "periods": [f"{m:%Y-%m}" for m in months]})
        if len(items) == 1:
            reads[0]["category"] = items[0]
        months = months[-1:]
    for month in months:
        if spending:
            reads.append({"operation": "expenses", "period": f"{month:%Y-%m}"})
        if staff:
            reads.append({"operation": "staff", "period": f"{month:%Y-%m}"})
    if unpaid:
        reads.append({"operation": "unpaid"})
    return reads if len(reads) <= 3 else []


def rupees(value):
    """12,34,567.50 in Indian digit groups, without a zero fraction."""
    whole, _, fraction = f"{Decimal(value):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    head = re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head)
    return "₹" + (f"{head}," if head else "") + tail + ("" if fraction == "00" else f".{fraction}")


def direct_read(question: str, current: date, *, followup=False):
    """(arguments, answer function) for a question the records answer without a model."""
    text = _normal(question)
    if DIRECT_UNPAID.fullmatch(text):
        return {"operation": "unpaid"}, _unpaid_answer
    total, absent = DIRECT_TOTAL.fullmatch(text), DIRECT_ABSENT.fullmatch(text)
    match = total or absent
    if not match or (followup and not match["month"]):
        return None
    month = _month(match["month"], current) if match["month"] else current
    if month is None:
        return None
    if total:
        return {"operation": "expenses", "period": f"{month:%Y-%m}"}, _total_answer
    count = match["count"]
    count = {"once": 1, "twice": 2}.get(count) or (
        int(count) if count.isdigit() else NUMBERS.index(count)
    )
    if count > 31:
        return None
    read = {"operation": "staff", "period": f"{month:%Y-%m}", "absences_more_than": count}
    return read, _absent_answer


def _label(period):
    return f"{date.fromisoformat(period):%B %Y}"


def _total_answer(result):
    total = Decimal(result["household_total_including_base_salaries"])
    ordinary = Decimal(result["matching_ordinary_expense_subtotal"])
    return (
        f"Household spending for {_label(result['period'])} is {rupees(total)}: "
        f"{rupees(ordinary)} in expenses and {rupees(total - ordinary)} in base salaries."
    )


def _unpaid_answer(result):
    records = result["records"]
    if not records:
        return "There are no unpaid bills on record."
    total = sum((Decimal(x["amount"]) for x in records), Decimal(0))
    lines = [f"• {x['label']}: {rupees(x['amount'])} ({_label(x['period'])})" for x in records]
    count = "1 unpaid bill" if len(records) == 1 else f"{len(records)} unpaid bills"
    return "\n".join(
        [f"There {'is' if len(records) == 1 else 'are'} {count}, {rupees(total)} in total:", *lines]
    )


def _absent_answer(result):
    count, month = result["absences_more_than"], _label(result["period"])
    days = f"{count} day{'' if count == 1 else 's'}"
    if not result["people"]:
        return f"Nobody was absent more than {days} in {month}."
    lines = [
        f"• {x['name']} ({x['role']}): {x['calculation']['absences']} days, "
        f"{x['calculation']['deductible_absences']} deducted from salary"
        for x in result["people"]
    ]
    return "\n".join([f"Absent more than {days} in {month}:", *lines])
