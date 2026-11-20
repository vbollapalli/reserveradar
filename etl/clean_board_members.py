"""Clean and load board_members.csv into the people and board_memberships
tables. Implements the tiered identity-matching rule from
docs/schema_rationale.md: a full name repeated across associations is
merged into one person only when at least two of its rows share the same
non-null email; otherwise each occurrence is kept as its own, flagged,
unconfirmed person. Safe to re-run: truncates people/board_memberships
(not associations) before reloading.
"""

import os
from datetime import datetime

import pandas as pd
import psycopg2
from dotenv import load_dotenv

CSV_PATH = os.path.join(os.path.dirname(__file__), "dataset", "board_members.csv")


def parse_date(value, field_name):
    if pd.isna(value) or str(value).strip() == "":
        return None
    raw = str(value).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized {field_name} format: {raw!r}")


def load_and_clean():
    df = pd.read_csv(CSV_PATH, dtype=str)

    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    if len(df) != before:
        print(f"Dropped {before - len(df)} exact duplicate row(s).")

    df["hoa_code"] = df["hoa_code"].str.strip()
    df["full_name"] = df["full_name"].str.strip()
    df["role"] = df["role"].str.strip()
    df["email"] = df["email"].apply(
        lambda v: None if pd.isna(v) or str(v).strip() == "" else str(v).strip().lower()
    )
    df["term_start"] = df["term_start"].apply(lambda v: parse_date(v, "term_start"))
    df["term_end"] = df["term_end"].apply(lambda v: parse_date(v, "term_end"))
    return df


def resolve_people(df):
    """Returns (people_rows, row_to_person_key): people_rows is the list of
    distinct people to insert, row_to_person_key maps each dataframe index
    to which one of them it belongs to."""
    people_rows = []
    row_to_person_key = {}
    next_key = 0

    name_key = df["full_name"].str.lower()
    for key_value, group in df.groupby(name_key, sort=False):
        display_name = group["full_name"].iloc[0]
        non_null_emails = group["email"].dropna().unique()
        emails_present = group["email"].notna().sum()

        if len(group) == 1:
            key = next_key
            next_key += 1
            idx = group.index[0]
            people_rows.append({"key": key, "full_name": display_name, "email": group.loc[idx, "email"]})
            row_to_person_key[idx] = key
            continue

        hoa_codes = ", ".join(group["hoa_code"].tolist())

        if len(non_null_emails) == 1 and emails_present >= 2:
            key = next_key
            next_key += 1
            people_rows.append({"key": key, "full_name": display_name, "email": non_null_emails[0]})
            for idx in group.index:
                row_to_person_key[idx] = key
            print(f"MERGED  : {display_name!r} -> one person across {hoa_codes} (matching email)")
        else:
            print(f"FLAGGED : {display_name!r} appears at {hoa_codes} with no corroborating "
                  f"email match -- kept as separate, unconfirmed people")
            for idx in group.index:
                key = next_key
                next_key += 1
                people_rows.append({"key": key, "full_name": display_name, "email": df.loc[idx, "email"]})
                row_to_person_key[idx] = key

    return people_rows, row_to_person_key


def to_param(value):
    if value is None:
        return None
    if pd.isna(value):
        return None
    return value


def load_to_supabase(df, people_rows, row_to_person_key):
    """people is never truncated -- an existing person (matched by exact
    full_name + email) keeps their id across runs; only a genuinely new
    person gets a freshly assigned one, continuing the identity sequence
    rather than restarting it. board_memberships is fully rebuilt each run,
    which is cheap and avoids having to diff membership changes."""
    load_dotenv()
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()

    cur.execute("truncate board_memberships restart identity;")

    key_to_person_id = {}
    new_count = 0
    for person in people_rows:
        full_name = to_param(person["full_name"])
        email = to_param(person["email"])
        cur.execute(
            "select id from people where full_name = %s and email is not distinct from %s;",
            (full_name, email),
        )
        existing = cur.fetchone()
        if existing:
            key_to_person_id[person["key"]] = existing[0]
        else:
            cur.execute(
                "insert into people (full_name, email) values (%s, %s) returning id;",
                (full_name, email),
            )
            new_id = cur.fetchone()[0]
            key_to_person_id[person["key"]] = new_id
            new_count += 1
            print(f"  NEW PERSON: {full_name!r} -> id {new_id}")

    for idx, row in df.iterrows():
        person_id = key_to_person_id[row_to_person_key[idx]]
        cur.execute(
            """
            insert into board_memberships
                (person_id, hoa_code, role, term_start, term_end)
            values (%s, %s, %s, %s, %s);
            """,
            (
                person_id, to_param(row["hoa_code"]), to_param(row["role"]),
                to_param(row["term_start"]), to_param(row["term_end"]),
            ),
        )

    conn.commit()
    cur.close()
    conn.close()
    print(f"\n{new_count} new people inserted, {len(key_to_person_id) - new_count} existing people reused.")
    print(f"Loaded {len(df)} board memberships across {len(key_to_person_id)} people.")
    return key_to_person_id


def print_review(df, people_rows, row_to_person_key, key_to_person_id):
    key_to_name = {p["key"]: p["full_name"] for p in people_rows}
    review = pd.DataFrame([
        {
            "hoa_code": row["hoa_code"],
            "person_id": key_to_person_id[row_to_person_key[idx]],
            "full_name": key_to_name[row_to_person_key[idx]],
            "role": row["role"],
        }
        for idx, row in df.iterrows()
    ])
    print("\n--- Board memberships (hoa_code, person_id, name, role) ---")
    print(review.sort_values(["hoa_code", "person_id"]).to_string(index=False))


def main():
    df = load_and_clean()
    people_rows, row_to_person_key = resolve_people(df)
    key_to_person_id = load_to_supabase(df, people_rows, row_to_person_key)
    print_review(df, people_rows, row_to_person_key, key_to_person_id)


if __name__ == "__main__":
    main()
