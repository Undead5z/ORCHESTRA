"""Compiled LangGraph workflow for sequential dynamic mission execution."""
from langgraph.graph import END, START, StateGraph
from app.orchestration.nodes import OrchestrationNodes
from app.orchestration.state import GraphState
from app.schemas.missions import MissionStatus


def build_mission_graph(nodes: OrchestrationNodes):
    graph = StateGraph(GraphState)
    for name in ("initialize", "plan", "schedule", "execute", "review", "verify", "report", "finalize"):
        graph.add_node(name, getattr(nodes, name))
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "plan")
    graph.add_conditional_edges("plan", lambda state: "end" if state["runtime"].status in {MissionStatus.FAILED, MissionStatus.NEEDS_CLARIFICATION, MissionStatus.CANCELLED} else "schedule", {"schedule": "schedule", "end": END})
    graph.add_conditional_edges("schedule", lambda state: "end" if state["runtime"].status in {MissionStatus.FAILED, MissionStatus.CANCELLED} else ("execute" if state["runtime"].current_task_id else "review"), {"execute": "execute", "review": "review", "end": END})
    graph.add_edge("execute", "schedule")
    graph.add_conditional_edges("review", lambda state: "end" if state["runtime"].status in {MissionStatus.FAILED, MissionStatus.CANCELLED} else "verify", {"verify": "verify", "end": END})
    graph.add_conditional_edges("verify", lambda state: "end" if state["runtime"].status in {MissionStatus.FAILED, MissionStatus.CANCELLED} else "report", {"report": "report", "end": END})
    graph.add_edge("report", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()
