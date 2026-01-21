# Review checklist

## Correctness
- Does every branch return what the caller expects, including the error path?
- Are empty lists, None and zero handled?
- Is shared state mutated by accident?
- Do loops terminate, and are retries bounded?

## Safety
- Is user input ever placed into a query, a shell command or a file path?
- Are secrets read from the environment and kept out of logs?
- Is there a timeout on every network call?

## Tests
- Is there a test that would fail without this change?
- Are failure cases tested, not only the happy path?
- Do tests avoid real network calls and real clocks?

## Readability
- Could a new teammate follow the function without opening other files?
- Are there magic numbers that deserve a name?
