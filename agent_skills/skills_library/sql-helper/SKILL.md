---
name: sql-helper
description: Write, explain or fix SQL queries for a given schema. Use when the user asks for a query, shares a database schema, wants a slow query explained, or gets a SQL error.
---

# SQL helper

1. Ask for the schema if it was not provided. Never guess table or column names.
2. Prefer explicit column lists over `select *`.
3. Use CTEs for anything with more than two joins so the query reads top to bottom.
4. Qualify every column with its table alias.
5. For aggregations, say what one row of the result means.
6. When fixing an error, quote the failing part and explain the cause before showing the corrected query.

## Safety

Only produce read queries unless the user explicitly asks for a change. When a change is asked for, wrap it in a transaction and show a select that previews the affected rows first.
