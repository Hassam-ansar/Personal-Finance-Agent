
-- ============================================
-- FinanceAI Database Schema
-- Phase 2: Database Development
-- ============================================

PRAGMA foreign_keys = ON;


-- ============================================
-- 1. CATEGORIES TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    name TEXT NOT NULL UNIQUE,

    category_type TEXT NOT NULL
        CHECK (category_type IN ('income', 'expense')),

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ============================================
-- 2. TRANSACTIONS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    transaction_type TEXT NOT NULL
        CHECK (transaction_type IN ('income', 'expense')),

    category_id INTEGER NOT NULL,

    amount REAL NOT NULL
        CHECK (amount > 0),

    description TEXT,

    transaction_date TEXT NOT NULL,

    payment_method TEXT,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (category_id)
        REFERENCES categories(id)
        ON DELETE RESTRICT
);


-- ============================================
-- 3. BUDGETS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    category_id INTEGER NOT NULL,

    month TEXT NOT NULL,

    budget_amount REAL NOT NULL
        CHECK (budget_amount > 0),

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (category_id)
        REFERENCES categories(id)
        ON DELETE RESTRICT,

    UNIQUE (category_id, month)
);


-- ============================================
-- 4. SAVINGS GOALS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS savings_goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    goal_name TEXT NOT NULL,

    target_amount REAL NOT NULL
        CHECK (target_amount > 0),

    current_amount REAL NOT NULL DEFAULT 0
        CHECK (current_amount >= 0),

    target_date TEXT,

    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'completed', 'cancelled')),

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 5 . Memory suggestion
-- ============================================

CREATE TABLE IF NOT EXISTS memory_suggestions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_key TEXT NOT NULL,
    memory_value TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    source_session_id TEXT,
    source_message TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending', 'approved', 'rejected')),
    created_at TEXT NOT NULL
);


-- ============================================
-- 5. DATABASE INDEXES
-- ============================================

CREATE INDEX IF NOT EXISTS idx_transactions_date
ON transactions(transaction_date);

CREATE INDEX IF NOT EXISTS idx_transactions_type
ON transactions(transaction_type);

CREATE INDEX IF NOT EXISTS idx_transactions_category
ON transactions(category_id);

CREATE INDEX IF NOT EXISTS idx_budgets_month
ON budgets(month);


-- ============================================
-- 6. DEFAULT CATEGORIES
-- ============================================

INSERT OR IGNORE INTO categories (name, category_type)
VALUES
    ('Salary', 'income'),
    ('Business', 'income'),
    ('Freelance', 'income'),
    ('Investment', 'income'),
    ('Other Income', 'income'),
    ('Food', 'expense'),
    ('Rent', 'expense'),
    ('Transport', 'expense'),
    ('Shopping', 'expense'),
    ('Entertainment', 'expense'),
    ('Healthcare', 'expense'),
    ('Education', 'expense'),
    ('Utilities', 'expense'),
    ('Other Expense', 'expense');
