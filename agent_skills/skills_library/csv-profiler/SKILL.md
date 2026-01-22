---
name: csv-profiler
description: Profile a csv file with row counts, column types, missing values and basic statistics. Use when the user provides csv data or a csv path and wants to understand its shape or quality before analysis.
---

# CSV profiler

Run the bundled script instead of computing statistics by hand, it is exact and fast:

```
scripts/profile_csv.py < data.csv
```

The script reads csv from standard input and prints json with `rows`, `columns` and per column `missing`, `unique` and, for numeric columns, `min`, `max` and `mean`.

After running it:

1. Report row and column counts.
2. Call out columns with more than 20 percent missing values.
3. Point out columns that look like ids (all values unique).
4. Suggest two or three questions the data could answer.
