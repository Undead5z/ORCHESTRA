# Workspace Security

Mission workspaces contain only `inputs`, `intermediate`, `outputs`, and `temporary`. Inputs are copied from supported local files; callers receive opaque IDs, never paths. Canonical containment is checked for every registered reference. Absolute paths, traversal, unknown IDs, cross-mission IDs, symlinks, and Windows reparse points in workspace components are rejected.

This is not an operating-system sandbox: a privileged concurrent filesystem attacker can still race path checks. Workspace metadata is in memory only.
