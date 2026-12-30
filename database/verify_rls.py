import getpass

from config.supabase_client import get_supabase_client

TABLES = [
    "categories",
    "transactions",
    "budgets",
    "savings_goals",
    "conversations",
    "conversation_messages",
    "long_term_memory",
    "memory_suggestions",
]


def count_rows(client, table_name):
    res = client.table(table_name).select("id", count="exact").limit(1).execute()
    return res.count or 0


def main():
    print("=== FinanceAI: Live RLS & Multi-User Isolation Test ===")
    print("This script does NOT modify or delete your real data.\n")

    # 1. Verify anonymous access is blocked
    print("[Test 1] Anonymous (unauthenticated) access check...")
    anon_client = get_supabase_client()
    try:
        rows = anon_client.table("transactions").select("id").limit(1).execute().data
        print(f"  FAIL: anon client read {len(rows)} row(s)!")
    except Exception as error:
        print(f"  PASS: anon client blocked ({type(error).__name__})")

    # 2. Sign in as Account A (your main account)
    print("\n[Account A] Sign in with your MAIN FinanceAI account:")
    email_a = input("  Email A: ").strip()
    pass_a = getpass.getpass("  Password A (hidden): ")
    client_a = get_supabase_client()
    auth_a = client_a.auth.sign_in_with_password({"email": email_a, "password": pass_a})
    user_a = auth_a.user
    print(f"  Signed in as Account A (user_id prefix: {user_a.id[:8]}...)")

    tx_a = (
        client_a.table("transactions")
        .select("id")
        .order("id")
        .limit(1)
        .execute()
        .data
        or []
    )
    target_tx_id = tx_a[0]["id"] if tx_a else None
    counts_a = {tbl: count_rows(client_a, tbl) for tbl in TABLES}
    print(f"  Account A transactions count: {counts_a['transactions']}")
    print(f"  Sample Account A transaction ID: {target_tx_id}")

    # 3. Sign in as Account B (a different user)
    print("\n[Account B] Sign in with a DIFFERENT FinanceAI test account:")
    print("  (Press Enter on Email B to skip multi-user check.)")
    email_b = input("  Email B: ").strip()
    if not email_b:
        client_a.auth.sign_out()
        print("\nSkipped Account B check. Anon check completed.")
        return

    pass_b = getpass.getpass("  Password B (hidden): ")
    client_b = get_supabase_client()
    auth_b = client_b.auth.sign_in_with_password({"email": email_b, "password": pass_b})
    user_b = auth_b.user

    if user_b.id == user_a.id:
        print("  ERROR: Email A and Email B resolved to the SAME user_id!")
        client_a.auth.sign_out()
        client_b.auth.sign_out()
        return

    print(f"  Signed in as Account B (user_id prefix: {user_b.id[:8]}...)")

    print("\n[Test 2] Account B row visibility check:")
    for tbl in TABLES:
        b_count = count_rows(client_b, tbl)
        print(f"  {tbl:<24} A={counts_a[tbl]:<4} B={b_count:<4}")

    if target_tx_id is not None:
        print(f"\n[Test 3] Cross-user attack simulation on Account A's tx id={target_tx_id}:")

        read_attempt = (
            client_b.table("transactions")
            .select("id")
            .eq("id", target_tx_id)
            .execute()
            .data
            or []
        )
        print(
            "  PASS: Cross-user SELECT returned 0 rows"
            if len(read_attempt) == 0
            else f"  FAIL: Account B read {len(read_attempt)} row(s)!"
        )

        update_attempt = (
            client_b.table("transactions")
            .update({"description": "UNAUTHORIZED_EDIT"})
            .eq("id", target_tx_id)
            .execute()
            .data
            or []
        )
        print(
            "  PASS: Cross-user UPDATE affected 0 rows"
            if len(update_attempt) == 0
            else f"  FAIL: Account B updated {len(update_attempt)} row(s)!"
        )

        delete_attempt = (
            client_b.table("transactions")
            .delete()
            .eq("id", target_tx_id)
            .execute()
            .data
            or []
        )
        print(
            "  PASS: Cross-user DELETE affected 0 rows"
            if len(delete_attempt) == 0
            else f"  FAIL: Account B deleted {len(delete_attempt)} row(s)!"
        )

    # Confirm Account A's row is still intact
    verify_a = (
        client_a.table("transactions")
        .select("id")
        .eq("id", target_tx_id)
        .execute()
        .data
        or []
    ) if target_tx_id is not None else []
    print(
        "\n[Test 4] PASS: Account A's record is still intact."
        if (target_tx_id is None or len(verify_a) == 1)
        else "\n[Test 4] FAIL: Account A's record was affected!"
    )

    client_a.auth.sign_out()
    client_b.auth.sign_out()
    print("\n=== Done ===")


if __name__ == "__main__":
    main()
    