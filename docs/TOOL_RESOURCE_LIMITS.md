# Tool Resource Limits

`Settings` centrally validates tool limits: per/aggregate input and output capacity, CSV rows/columns, PDF pages, text extraction, chart points, argument/result bytes, mission/task executions, and mission/task attempts. Workspace imports/publication enforce count and byte capacity; handlers enforce CSV/document limits; dispatcher enforces arguments/results, shared budgets, cooperative cancellation, and mission deadlines.

Deadlines and cancellation are cooperative checks before admission and after synchronous handlers return. Pandas, PyMuPDF, and Matplotlib cannot be forcibly interrupted in this phase.
