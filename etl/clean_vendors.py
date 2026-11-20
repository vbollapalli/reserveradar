"""Clean and load vendors_intake.csv into vendors and association_vendors.

Vendors are merged into one real company when normalized phone OR
normalized email matches across rows -- confirmed via EDA that both
signals agree perfectly for all 3 duplicate groups in this dataset.
Not matched by name: 2 of the 3 real duplicates have genuinely
different name strings ("Bright Path Landscaping" vs "...LLC",
"Reliable Electric" vs "Reliable Electrical Services"), so name can't
be the key.

Safe to re-run: vendors is never truncated (append-safe, same pattern
as people); association_vendors is fully rebuilt each run.
"""

import os
import re

import pandas as pd
import psycopg2
from dotenv import load_dotenv

CSV_PATH = os.path.join(os.path.dirname(__file__), "dataset", "vendors_intake.csv")
NAME_SUFFIXES = (" LLC", " INC", " INC.", " CO.", " CORP", " CORPORATION")


def normalize_phone_digits(value):
    if pd.isna(value):
        return None
    return re.sub(r"\D", "", str(value))


def format_phone(digits):
    if not digits or len(digits) != 10:
        return digits
    return f"({digits[0:3]})-{digits[3:6]}-{digits[6:10]}"


def normalize_email(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    return str(value).strip().lower()


def parse_bool_tristate(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    raw = str(value).strip().lower()
    if raw in ("yes", "y"):
        return True
    if raw in ("no", "n"):
        return False
    raise ValueError(f"unrecognized coi_on_file value: {value!r}")


def split_list(value, delimiter):
    if pd.isna(value) or str(value).strip() == "":
        return []
    return [item.strip() for item in str(value).split(delimiter) if item.strip()]


def pick_canonical_name(names):
    for name in names:
        if not any(name.upper().endswith(suffix) for suffix in NAME_SUFFIXES):
            return name
    return names[0]


class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, x, y):
        rx, ry = self.find(x), self.find(y)
        if rx != ry:
            self.parent[rx] = ry


def load_and_clean():
    df = pd.read_csv(CSV_PATH, dtype=str).reset_index(drop=True)

    df["vendor_name"] = df["vendor_name"].str.strip()
    df["trade"] = df["trade"].str.strip()
    df["_phone_digits"] = df["phone"].apply(normalize_phone_digits)
    df["_email_norm"] = df["email"].apply(normalize_email)
    df["_coi"] = df["coi_on_file"].apply(parse_bool_tristate)
    df["_serves"] = df["serves_hoa_codes"].apply(lambda v: split_list(v, ";"))
    df["_areas"] = df["service_area"].apply(lambda v: split_list(v, ","))

    n = len(df)
    uf = UnionFind(n)

    # Merge rows whose normalized phone matches...
    for _, idxs in df.groupby("_phone_digits").groups.items():
        idxs = list(idxs)
        for i in range(1, len(idxs)):
            uf.union(idxs[0], idxs[i])

    # ...or whose normalized email matches (both checked independently;
    # the EDA showed they agree perfectly, but either alone is sufficient).
    for _, idxs in df.groupby("_email_norm").groups.items():
        idxs = list(idxs)
        for i in range(1, len(idxs)):
            uf.union(idxs[0], idxs[i])

    groups = {}
    for i in range(n):
        groups.setdefault(uf.find(i), []).append(i)

    vendor_records = []
    for group_idxs in groups.values():
        rows = df.loc[group_idxs]
        names = rows["vendor_name"].tolist()
        canonical_name = pick_canonical_name(names)

        if len(group_idxs) > 1:
            print(f"MERGED  : {names} -> {canonical_name!r} ({len(group_idxs)} source rows)")

        trades = rows["trade"].unique()
        if len(trades) > 1:
            print(f"  WARNING: {canonical_name!r} has inconsistent trade values: {list(trades)}")

        coi_values = rows["_coi"].tolist()
        if True in coi_values and False in coi_values:
            print(f"  WARNING: {canonical_name!r} has conflicting coi_on_file values -- defaulting to True")
        coi = True if True in coi_values else (False if False in coi_values else None)

        serves = sorted(set(code for lst in rows["_serves"] for code in lst))
        areas = sorted(set(area for lst in rows["_areas"] for area in lst))

        vendor_records.append({
            "vendor_name": canonical_name,
            "trade": str(trades[0]),
            "phone_digits": rows["_phone_digits"].iloc[0],
            "email": rows["_email_norm"].iloc[0],
            "coi_on_file": coi,
            "service_area": areas,
            "serves_hoa_codes": serves,
        })

    prospect_count = sum(1 for v in vendor_records if not v["serves_hoa_codes"])
    print(f"\n{len(vendor_records)} real vendor(s) after merging, {prospect_count} prospect(s) serving no association.")
    return vendor_records


def load_to_supabase(vendor_records):
    load_dotenv()
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()

    cur.execute("truncate association_vendors restart identity;")

    pending_associations = []
    new_count = 0
    for vendor in vendor_records:
        phone = format_phone(vendor["phone_digits"])
        email = vendor["email"]
        cur.execute(
            "select id from vendors where phone is not distinct from %s or email is not distinct from %s;",
            (phone, email),
        )
        existing = cur.fetchone()
        if existing:
            vendor_id = existing[0]
            cur.execute(
                """
                update vendors set vendor_name = %s, trade = %s, coi_on_file = %s, service_area = %s
                where id = %s;
                """,
                (vendor["vendor_name"], vendor["trade"], vendor["coi_on_file"], vendor["service_area"], vendor_id),
            )
        else:
            cur.execute(
                """
                insert into vendors (vendor_name, trade, phone, email, coi_on_file, service_area)
                values (%s, %s, %s, %s, %s, %s) returning id;
                """,
                (vendor["vendor_name"], vendor["trade"], phone, email, vendor["coi_on_file"], vendor["service_area"]),
            )
            vendor_id = cur.fetchone()[0]
            new_count += 1
            print(f"  NEW VENDOR: {vendor['vendor_name']!r} -> id {vendor_id}")

        pending_associations.append((vendor_id, vendor["serves_hoa_codes"]))

    for vendor_id, hoa_codes in pending_associations:
        for hoa_code in hoa_codes:
            cur.execute(
                """
                insert into association_vendors (vendor_id, hoa_code)
                values (%s, %s) on conflict (vendor_id, hoa_code) do nothing;
                """,
                (vendor_id, hoa_code),
            )

    conn.commit()
    cur.close()
    conn.close()
    print(f"\n{new_count} new vendor(s) inserted, {len(pending_associations) - new_count} existing reused.")


def main():
    vendor_records = load_and_clean()
    load_to_supabase(vendor_records)


if __name__ == "__main__":
    main()
