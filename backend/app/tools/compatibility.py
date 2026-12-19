"""Registered file readers and processors, shared by planning and dispatch."""
import re

READERS = {".pdf": "read_pdf", ".txt": "read_text", ".md": "read_text"}
TABLE_TOOLS = frozenset({
    "inspect_csv", "calculate_statistics", "check_missing_values", "group_data",
    "filter_data", "clean_dataset", "export_csv", "generate_chart", "generate_comparison_chart",
})


def compatible(tool, suffix):
    if tool in TABLE_TOOLS:
        return suffix == ".csv"
    if tool in READERS.values():
        return READERS.get(suffix) == tool
    return True


def document_comparison(runtime):
    objective = runtime.definition.input.objective.lower()
    return (len(runtime.inputs) > 1
            and all(v["media_type"] in READERS for v in runtime.inputs.values())
            and re.search(r"\b(compare\w*|comparison|contrast\w*|reconcile\w*|consolidat\w*|synthesi\w*|cross.check\w*)\b", objective)
            and not re.search(r"\b(calculate\w*|compute\w*|sum|average|arithmetic|multiply|subtract|divide|percentage)\b", objective))
