"""Clean and load hoas_export.csv into the associations table.

Every missing-value conversion (N/A, TBD, blank) is printed during the run
rather than silently absorbed -- see docs/schema_rationale.md for why.
Safe to re-run: truncates associations (cascading to board_memberships)
before reloading.
"""

import calendar
import os
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd
import psycopg2
from dotenv import load_dotenv

CSV_PATH = os.path.join(os.path.dirname(__file__), "dataset", "hoas_export.csv")

VALID_STATE_CODES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL",
    "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT",
    "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}
STATE_NAME_TO_CODE = {"california": "CA", "calif": "CA"}
MONTH_NAME_TO_NUM = {name: num for num, name in enumerate(calendar.month_name) if name}


def parse_state(value, hoa_code):
    if pd.isna(value) or str(value).strip() == "":
        return None
    raw = str(value).strip()
    upper = raw.upper().rstrip(".")
    if upper in VALID_STATE_CODES:
        if upper != raw:
            print(f"  [{hoa_code}] state {raw!r} -> {upper!r}")
        return upper
    code = STATE_NAME_TO_CODE.get(raw.lower().rstrip("."))
    if code is None:
        raise ValueError(f"[{hoa_code}] unrecognized state: {raw!r}")
    print(f"  [{hoa_code}] state {raw!r} -> {code!r}")
    return code


def parse_currency(value, hoa_code, field_name):
    if pd.isna(value):
        return None
    raw = str(value).strip()
    if raw.upper() in ("N/A", "TBD"):
        print(f"  [{hoa_code}] {field_name} was {raw!r} -> NULL")
        return None
    if raw == "":
        return None
    cleaned = raw.replace("$", "").replace(",", "")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"[{hoa_code}] unrecognized {field_name}: {raw!r}")
    if amount == 0:
        print(f"  [{hoa_code}] {field_name} is $0 -- likely a placeholder, not a confirmed true value")
    return amount


def parse_fiscal_month(value, hoa_code):
    if pd.isna(value) or str(value).strip() == "":
        return None
    raw = str(value).strip()
    if raw.isdigit():
        month = int(raw)
    else:
        month = MONTH_NAME_TO_NUM.get(raw.title())
        if month is None:
            raise ValueError(f"[{hoa_code}] unrecognized fiscal_year_end: {raw!r}")
    if not 1 <= month <= 12:
        raise ValueError(f"[{hoa_code}] fiscal_year_end out of range: {raw!r}")
    return month


def parse_reserve_study_date(value, hoa_code):
    if pd.isna(value):
        return None
    raw = str(value).strip()
    if raw.upper() == "N/A":
        print(f"  [{hoa_code}] last_reserve_study was {raw!r} -> NULL")
        return None
    if raw == "":
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        pass
    for fmt in ("%B %Y", "%m/%Y"):
        try:
            parsed = datetime.strptime(raw, fmt).date().replace(day=1)
            print(f"  [{hoa_code}] last_reserve_study {raw!r} has no day given -- defaulting to the 1st")
            return parsed
        except ValueError:
            continue
    raise ValueError(f"[{hoa_code}] unrecognized last_reserve_study format: {raw!r}")


def parse_bool(value, hoa_code):
    raw = str(value).strip().lower()
    if raw not in ("yes", "no"):
        raise ValueError(f"[{hoa_code}] unrecognized has_reserve_study: {value!r}")
    return raw == "yes"


def load_and_clean():
    df = pd.read_csv(CSV_PATH, dtype=str)
    missing_email_count = 0
    records = []

    for _, row in df.iterrows():
        hoa_code = row["hoa_code"].strip()

        has_study = parse_bool(row["has_reserve_study"], hoa_code)
        last_study = parse_reserve_study_date(row["last_reserve_study"], hoa_code)
        if not has_study and last_study is not None:
            print(f"  [{hoa_code}] has_reserve_study is No but last_reserve_study was set -- forcing to NULL")
            last_study = None

        unit_count = row["unit_count"]
        unit_count = None if pd.isna(unit_count) or str(unit_count).strip() == "" else int(unit_count)
        if unit_count is None:
            print(f"  [{hoa_code}] unit_count missing -> NULL")

        email = row["board_email"]
        email = None if pd.isna(email) or str(email).strip() == "" else str(email).strip()
        if email is None:
            missing_email_count += 1

        records.append({
            "hoa_code": hoa_code,
            "association_name": row["association_name"].strip(),
            "city": row["city"].strip(),
            "state": parse_state(row["state"], hoa_code),
            "unit_count": unit_count,
            "monthly_dues": parse_currency(row["monthly_dues"], hoa_code, "monthly_dues"),
            "fiscal_year_end": parse_fiscal_month(row["fiscal_year_end"], hoa_code),
            "reserve_balance": parse_currency(row["reserve_balance"], hoa_code, "reserve_balance"),
            "last_reserve_study": last_study,
            "has_reserve_study": has_study,
            "board_email": email,
        })

    print(f"\n{missing_email_count} association(s) have no board_email on file.")
    return pd.DataFrame(records)


def to_param(value):
    """pandas upcasts an int column to float64 when any row is None (NaN
    stands in for the missing ones, and real values become e.g. 120.0
    instead of 120) -- psycopg2 has no idea what to do with a numpy NaN,
    so convert it back to a clean Python None/int right before sending it."""
    if pd.isna(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def load_to_supabase(df):
    load_dotenv()
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()

    cur.execute("truncate associations restart identity cascade;")

    for _, row in df.iterrows():
        cur.execute(
            """
            insert into associations
                (hoa_code, association_name, city, state, unit_count, monthly_dues,
                 fiscal_year_end, reserve_balance, last_reserve_study, has_reserve_study, board_email)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            tuple(to_param(row[col]) for col in [
                "hoa_code", "association_name", "city", "state", "unit_count",
                "monthly_dues", "fiscal_year_end", "reserve_balance",
                "last_reserve_study", "has_reserve_study", "board_email",
            ]),
        )

    conn.commit()
    cur.close()
    conn.close()
    print(f"\nLoaded {len(df)} associations.")


def main():
    df = load_and_clean()
    review = df.sort_values(["city", "hoa_code"])
    print("\n--- Cleaned data (grouped by city, ordered by hoa_code) ---")
    print(review.to_string(index=False))
    load_to_supabase(df)


if __name__ == "__main__":
    main()
