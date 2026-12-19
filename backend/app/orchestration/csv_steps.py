"""Bind explicit multi-step CSV requests to ordered worker calls."""
import re


def csv_steps(runtime):
    if len(runtime.inputs) != 1:
        return []
    file_id, source = next(iter(runtime.inputs.items()))
    if source["media_type"] != ".csv":
        return []
    text = runtime.definition.input.objective.strip()
    means = re.fullmatch(
        r"Calculate mean (\w+) by (\w+) and separately by (\w+)\. "
        r"Identify the highest-ranked \3 by mean \1\. Chart the \2 means and generate a PDF report\.", text, re.I)
    if means:
        column, first, second = means.groups()
        return [("inspect_csv", dict(file_id=file_id))] + [
            ("group_data", dict(file_id=file_id, group_by=[key], column=column, operation="mean"))
            for key in (first, second)]
    clean = re.fullmatch(
        r"Inspect the CSV and count missing values\. Remove exact duplicates, trim (\w+) and (\w+), "
        r"then drop rows missing (\w+)\. Export the cleaned CSV and summarize the changes\.", text, re.I)
    if clean:
        a, b, required = clean.groups()
        ops = [dict(operation="drop_duplicates"), dict(operation="trim", column=a),
               dict(operation="trim", column=b), dict(operation="drop_missing", column=required)]
        return [("inspect_csv", dict(file_id=file_id)), ("check_missing_values", dict(file_id=file_id)),
                ("clean_dataset", dict(file_id=file_id, operations=ops)), ("export_csv", {})]
    return []


def recap(records):
    lines = []
    for record in records:
        tool = record.metadata.tool_id
        data = record.data
        if tool == "group_data":
            args = record.metadata.validated_arguments
            key, = args["group_by"]
            metric = args["column"]
            rows = sorted(data["rows"], key=lambda r: r[metric], reverse=True)
            lines.append(f"Mean {metric} by {key} (highest first): " +
                         ", ".join(f"{row[key]}: {row[metric]:.6g}" for row in rows))
        if tool == "check_missing_values":
            lines.append("Missing: " + ", ".join(f"{k}: {v['count']}" for k, v in data["missing"].items()))
        if tool == "clean_dataset":
            lines.append(f"Cleaned {data['original_rows']} rows to {data['result_rows']} rows.")
    return lines
