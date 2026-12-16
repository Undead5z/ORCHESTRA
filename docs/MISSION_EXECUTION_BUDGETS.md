# Mission Execution Budgets

Settings bound tasks, graph steps, logical agent calls, real generation requests, observed token usage, and deadline. Agent corrections count as additional generation requests. Missing usage marks totals incomplete rather than zero. Admission checks run before every agent call; measured token limits are enforced after responses and are therefore conservative, not an assertion of an exact pre-response cap.
