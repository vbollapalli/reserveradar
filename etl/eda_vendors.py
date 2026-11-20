"""Exploratory analysis of vendors_intake.csv before writing the real
cleaning/dedup script. Read-only -- doesn't touch Supabase."""

import os
import re
from difflib import SequenceMatcher
from itertools import combinations

import pandas as pd

CSV_PATH = os.path.join(os.path.dirname(__file__), "dataset", "vendors_intake.csv")

pd.set_option("display.width", 160)
pd.set_option("display.max_colwidth", 40)


def section(title):
    print(f"\n{'=' * 10} {title} {'=' * 10}")


def normalize_phone(value):
    return re.sub(r"\D", "", str(value)) if pd.notna(value) else None


def main():
    df = pd.read_csv(CSV_PATH, dtype=str)

    section("Shape / columns")
    print(df.shape)
    print(df.dtypes)

    section("Raw data")
    print(df.to_string(index=False))

    section("Exact duplicate vendor_name values")
    name_counts = df["vendor_name"].value_counts()
    print(name_counts[name_counts > 1])

    section("Grouped by normalized phone (digits only)")
    df["_phone_norm"] = df["phone"].apply(normalize_phone)
    for phone, group in df.groupby("_phone_norm"):
        if len(group) > 1:
            print(f"\nphone {phone}:")
            print(group[["vendor_name", "email", "serves_hoa_codes"]].to_string(index=False))

    section("Grouped by normalized email")
    df["_email_norm"] = df["email"].str.strip().str.lower()
    for email, group in df.groupby("_email_norm"):
        if len(group) > 1:
            print(f"\nemail {email}:")
            print(group[["vendor_name", "phone", "serves_hoa_codes"]].to_string(index=False))

    section("Fuzzy name similarity (ratio >= 0.6, excluding exact matches)")
    names = df["vendor_name"].unique()
    for a, b in combinations(names, 2):
        ratio = SequenceMatcher(None, a.lower(), b.lower()).ratio()
        if ratio >= 0.6 and a != b:
            print(f"  {ratio:.2f}  {a!r} <-> {b!r}")

    section("coi_on_file raw value counts")
    print(df["coi_on_file"].value_counts(dropna=False))

    section("trade value counts")
    print(df["trade"].value_counts())

    section("Prospects (blank serves_hoa_codes)")
    prospects = df[df["serves_hoa_codes"].isna() | (df["serves_hoa_codes"].str.strip() == "")]
    print(prospects[["vendor_name", "trade"]].to_string(index=False))

    section("Distinct hoa_codes referenced in serves_hoa_codes")
    all_codes = set()
    for value in df["serves_hoa_codes"].dropna():
        all_codes.update(code.strip() for code in value.split(";"))
    print(sorted(all_codes))

    section("Distinct towns referenced in service_area")
    all_towns = set()
    for value in df["service_area"].dropna():
        all_towns.update(town.strip() for town in value.split(","))
    print(sorted(all_towns))


if __name__ == "__main__":
    main()
