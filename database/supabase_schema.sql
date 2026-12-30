



REVOKE ALL ON TABLE
    public.categories,
    public.transactions,
    public.budgets,
    public.savings_goals,
    public.conversations,
    public.conversation_messages,
    public.long_term_memory,
    public.memory_suggestions
FROM anon;

GRANT USAGE ON SCHEMA public TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.categories,
    public.transactions,
    public.budgets,
    public.savings_goals,
    public.conversations,
    public.conversation_messages,
    public.long_term_memory,
    public.memory_suggestions
TO authenticated;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO authenticated;