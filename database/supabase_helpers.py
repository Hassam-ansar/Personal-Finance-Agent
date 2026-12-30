import calendar

DEFAULT_CATEGORIES = [
    ("Salary", "income"),
    ("Freelance", "income"),
    ("Investment", "income"),
    ("Bonus", "income"),
    ("Other Income", "income"),
    ("Food", "expense"),
    ("Rent", "expense"),
    ("Utilities", "expense"),
    ("Transport", "expense"),
    ("Healthcare", "expense"),
    ("Education", "expense"),
    ("Entertainment", "expense"),
    ("Shopping", "expense"),
    ("Other Expense", "expense"),
]


def month_bounds(month: str) -> tuple[str, str]:
    """Return (first_day, last_day) ISO dates for a YYYY-MM string."""
    year, month_num = map(int, month.split("-"))
    last_day = calendar.monthrange(year, month_num)[1]
    return (
        f"{year:04d}-{month_num:02d}-01",
        f"{year:04d}-{month_num:02d}-{last_day:02d}",
    )


def ensure_default_categories(client) -> None:
    """Seed starter categories for a brand-new user who has none yet."""
    existing = (
        client.table("categories")
        .select("id")
        .limit(1)
        .execute()
        .data
        or []
    )
    if existing:
        return

    payload = [
        {"name": name, "category_type": category_type}
        for name, category_type in DEFAULT_CATEGORIES
    ]
    client.table("categories").insert(payload).execute()


def get_user_categories(client, category_type: str | None = None) -> list[dict]:
    """Return categories for the logged-in user (RLS-filtered)."""
    ensure_default_categories(client)
    query = client.table("categories").select("id, name, category_type, created_at")
    if category_type is not None:
        query = query.eq("category_type", category_type)
    return query.order("name").execute().data or []


def get_user_categories_map(client) -> dict[int, dict]:
    """Return {category_id: category_row} for the logged-in user (RLS-filtered)."""
    rows = get_user_categories(client)
    return {row["id"]: row for row in rows}