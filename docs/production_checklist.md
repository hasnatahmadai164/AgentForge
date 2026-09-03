# Production checklist

Use this before putting any project in front of real users.

## Security

- [ ] api keys are on and come from a secret manager
- [ ] inputs have length limits, and uploads have size and type limits
- [ ] prompt injection checks run on user text and on retrieved text
- [ ] personal data is redacted before it reaches a hosted model or a log
- [ ] tools have the least access they need, and write tools need approval
- [ ] generated code and file access run in a container, not only in a restricted subprocess
- [ ] the container runs as a non root user with no secrets it does not need
- [ ] CORS lists exact origins

## Reliability

- [ ] every model call has a timeout and a bounded retry with backoff
- [ ] every agent loop has a step limit
- [ ] there is a fallback when the main model is down
- [ ] background work is idempotent, so a retry or restart does not repeat it
- [ ] queues are bounded and say so with a clear status when full
- [ ] health checks exist and are used

## Cost

- [ ] token usage and cost are recorded per request
- [ ] there is a budget or quota per user, and a global one
- [ ] repeated work is cached, and cache keys include the prompt version
- [ ] cheap models handle simple requests

## Quality

- [ ] there is an evaluation set that comes from real usage
- [ ] changes to prompts, models or retrieval are compared on that set before release
- [ ] prompts are versioned and can be rolled back
- [ ] failures are reviewed regularly

## Operations

- [ ] logs are structured and carry a request id
- [ ] traces show which step was slow or failed
- [ ] alerts exist for error rate, latency and spend
- [ ] state that must survive a restart is in a database, not in memory
- [ ] there is a documented way to delete a user's data

## Compliance

- [ ] you know where each provider processes and stores data
- [ ] users are told when they talk to an AI
- [ ] retention periods are set for chats, memories and logs
