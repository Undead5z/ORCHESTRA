"""Compact registry context and constrained opaque identifier choices."""
from app.schemas.tasks import WorkerDecision


def tool_context(tools):
    return {t.tool_id: dict(permission=t.allowed_capabilities,
            arguments={name: field.get("type", field.get("enum","value"))
                       for name,field in t.arguments_schema.get("properties",{}).items()},
            required=t.arguments_schema.get("required",[])) for t in tools}


def decision_contract(tools, files, observations, local, covered=False, pending=False):
    if not local or not tools or not files:
        return WorkerDecision
    ids = list(files) + [a for o in observations for a in o.artifact_references]
    results = [o.result_id for o in observations if o.status=="succeeded"]

    class LocalDecision(WorkerDecision):
        @classmethod
        def model_json_schema(cls, **kwargs):
            schema = super().model_json_schema(**kwargs)
            pages = [o for o in observations if o.tool_id=="read_pdf" and o.status=="succeeded"]
            if covered:
                schema["$defs"]["WorkerDecisionType"]["enum"] = ["complete_task", "blocked"]
                schema["$defs"].pop("ProposedToolCall")
                fields = schema["properties"]
                fields["outcome"] = {"type":"string"}
                fields["evidence_references"]["items"]["enum"] = results
                keys = ["decision","outcome","evidence_references"]
                if pages:
                    keys.append("citations")
                    fields["citations"]["minItems"] = 1
                    props = schema["$defs"]["PageCitation"]["properties"]
                    props["source_id"]["enum"] = list({o.data["source_id"] for o in pages})
                    props["result_id"]["enum"] = [o.result_id for o in pages]
                    props["page"]["enum"] = sorted({p["page"] for o in pages for p in o.data["pages"]})
                else:
                    schema["$defs"].pop("PageCitation")
                schema["required"] = keys
                schema["properties"] = {k:fields[k] for k in keys+["blocking_reason"]}
                return schema
            if pending:
                schema["$defs"]["WorkerDecisionType"]["enum"] = ["request_tools", "blocked"]
            schema["properties"].pop("citations")
            schema["$defs"].pop("PageCitation")
            call = schema["$defs"]["ProposedToolCall"]
            props = call["properties"]
            props["tool_id"]["enum"] = [t.tool_id for t in tools]
            props["required_permission"]["enum"] = sorted({p for t in tools for p in t.allowed_capabilities})
            call["required"] = ["tool_id","arguments","purpose","required_permission"]
            fields = {}
            for t in tools:
                for key, field in t.arguments_schema.get("properties",{}).items():
                    if "$ref" not in str(field):
                        if key in fields and fields[key] != field:
                            fields[key] = {}
                        else:
                            fields[key] = field
            if ids:
                fields["file_id"] = {"type":"string","enum":ids}
            # Ollama emits properties in schema order. Keep grouping keys ahead
            # of the value column and disallow invented argument names.
            fields = {k:fields[k] for k in ["file_id","group_by","column","operation",*fields] if k in fields}
            if any("operations" in t.arguments_schema.get("properties",{}) for t in tools):
                fields["operations"] = {"type":"array","items":{"type":"object","additionalProperties":True}}
            props["arguments"] = {"type":"object","properties":fields,"additionalProperties":False}
            if pending and len(tools) == 1 and tools[0].tool_id == "group_data":
                props["arguments"]["required"] = ["file_id", "group_by", "column", "operation"]
            if results:
                # Keep only actual dispatcher IDs in the local evidence grammar.
                schema["properties"]["evidence_references"]["items"]["enum"] = results
            return schema

    return LocalDecision
