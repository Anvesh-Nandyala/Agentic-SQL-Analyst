from langgraph.graph import StateGraph, START, END

from .state import SQLAgentState
from .config import MAX_ATTEMPTS

from .nodes import (
    input_guardrail,
    discover_schema,
    generate_sql,
    validate_query,
    human_approval_node,
    execute_query,
    generate_answer,
    failure_handler
)


def route_input(state: SQLAgentState):

    if state["status"] == "rejected":
        return END

    return "discover_schema"


def route_schema(state: SQLAgentState):

    if state["status"] == "rejected":
        return END

    return "generate_sql"


def route_generation(state: SQLAgentState):

    if state.get("error") == "rate_limit":
        return END

    if state["status"] == "generated":
        return "validate_query"

    if state["status"] in [
        "metadata",
        "conversation",
        "clarification",
        "rejected"
    ]:
        return END

    if state["attempts"] < MAX_ATTEMPTS:
        return "generate_sql"

    return "failure"

def route_validation(state: SQLAgentState):

    if state["status"] == "valid":
        return "human_approval"

    if state["attempts"] < MAX_ATTEMPTS:
        return "generate_sql"

    return "failure"


def route_approval(state: SQLAgentState):

    if state["status"] == "approved":
        return "execute_query"

    if state["status"] == "edited":
        return "validate_query"

    return END


def route_execution(state: SQLAgentState):

    if state["status"] == "success":
        return "generate_answer"

    if state["status"] == "rejected":
        return END

    if state["attempts"] < MAX_ATTEMPTS:
        return "generate_sql"

    return "failure"


builder = StateGraph(SQLAgentState)

builder.add_node(
    "input_guardrail",
    input_guardrail
)

builder.add_node(
    "discover_schema",
    discover_schema
)

builder.add_node(
    "generate_sql",
    generate_sql
)

builder.add_node(
    "validate_query",
    validate_query
)

builder.add_node(
    "human_approval",
    human_approval_node
)

builder.add_node(
    "execute_query",
    execute_query
)

builder.add_node(
    "generate_answer",
    generate_answer
)

builder.add_node(
    "failure",
    failure_handler
)

builder.add_edge(
    START,
    "input_guardrail"
)

builder.add_conditional_edges(
    "input_guardrail",
    route_input,
    ["discover_schema", END]
)

builder.add_conditional_edges(
    "discover_schema",
    route_schema,
    ["generate_sql", END]
)

builder.add_conditional_edges(
    "generate_sql",
    route_generation,
    ["validate_query", "generate_sql", "failure", END]
)

builder.add_conditional_edges(
    "validate_query",
    route_validation,
    ["human_approval", "generate_sql", "failure"]
)

builder.add_conditional_edges(
    "human_approval",
    route_approval,
    ["execute_query", "validate_query", END]
)

builder.add_conditional_edges(
    "execute_query",
    route_execution,
    ["generate_answer", "generate_sql", "failure", END]
)

builder.add_edge("generate_answer", END)

builder.add_edge("failure", END)
