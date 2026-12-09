import json

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

from langgraph.types import interrupt
from groq import RateLimitError

from .state import SQLAgentState

from .config import (
    MAX_QUESTION_LENGTH,
    MAX_EDITS,
    MAX_RESULT_BYTES
)

from .model import llm, sql_generator

from .prompts import (
    SQL_SYSTEM_PROMPT,
    ANSWER_SYSTEM_PROMPT
)

from .tools import (
    list_tables,
    get_schema,
    check_sql,
    execute_sql
)


def input_guardrail(state: SQLAgentState) -> dict:

    question = state.get("question", "").strip()

    if not question:
        return {
            "status": "rejected",
            "answer": "Question cannot be empty."
        }

    if len(question) > MAX_QUESTION_LENGTH:
        return {
            "status": "rejected",
            "answer": "Question exceeds the allowed length."
        }

    if "\x00" in question:
        return {
            "status": "rejected",
            "answer": "Invalid characters in input."
        }

    return {
        "question": question,
        "status": "pending",
        "attempts": 0,
        "edits": 0,
        "query": "",
        "validated_query": "",
        "approved_query": "",
        "error": "",
        "result": {},
        "answer": ""
    }


def discover_schema(state: SQLAgentState) -> dict:

    try:
        tables = list_tables.invoke({})

        schema = {}

        for table in tables:

            table_schema = get_schema.invoke({
                "table_name": table
            })

            if "error" in table_schema:
                raise ValueError("Schema discovery failed")

            schema[table] = table_schema

        return {
            "schema": schema
        }

    except Exception:
        return {
            "status": "rejected",
            "answer": "Unable to retrieve the database schema."
        }


def generate_sql(state: SQLAgentState) -> dict:

    attempts = state.get("attempts", 0) + 1

    context = {
        "question": state["question"],
        "database_schema": state["schema"],
        "previous_query": state.get("query", ""),
        "previous_error": state.get("error", "")
    }

    messages = [
        SystemMessage(content=SQL_SYSTEM_PROMPT),
        HumanMessage(
            content=json.dumps(context, indent=2)
        )
    ]

    base_update = {
        "attempts": attempts,
        "approved_query": "",
        "validated_query": ""
    }

    try:

        response = sql_generator.invoke(messages)
        if response.action == "conversation":
            return {
                **base_update,
                "query": "",
                "status": "conversation",
                "answer": response.message,
                "error": ""
            }

        if response.action == "primary_keys":

            lines = [
                "| Table | Primary Key |",
                "|---|---|"
            ]

            for table_name, schema in sorted(
                state["schema"].items()
            ):

                primary_keys = [
                    col["name"]
                    for col in schema["columns"]
                    if col["primary_key"]
                ]

                keys = (
                    ", ".join(primary_keys)
                    if primary_keys
                    else "None visible"
                )

                lines.append(
                    f"| {table_name} | {keys} |"
                )

            answer = (
                "### Primary Keys in Authorized Tables\n\n"
                + "\n".join(lines)
            )

            return {
                **base_update,
                "query": "",
                "status": "metadata",
                "answer": answer,
                "error": ""
            }

        if response.action == "metadata":

            return {
                **base_update,
                "query": "",
                "status": "metadata",
                "answer": response.message,
                "error": ""
            }

        if response.action == "clarify":

            return {
                **base_update,
                "status": "clarification",
                "answer": response.message
            }

        if response.action == "refuse":

            return {
                **base_update,
                "status": "rejected",
                "answer": response.message
            }

        return {
            **base_update,
            "query": response.query,
            "explanation": response.explanation,
            "status": "generated",
            "error": ""
        }
    except RateLimitError as e:

        retry_after = e.response.headers.get("retry-after")

        message = "Groq API rate limit exceeded."

        if retry_after:
            message += f" Please retry after {retry_after} seconds."
        else:
            message += " Please try again later."

        return {
            **base_update,
            "status": "error",
            "error": "rate_limit",
            "answer": message
        }

    except Exception:

        import logging

        logging.getLogger(__name__).exception(
            "SQL generation failed"
        )

        return {
            **base_update,
            "status": "error",
            "error": "SQL generation failed."
        }



def validate_query(state: SQLAgentState) -> dict:

    result = check_sql.invoke({
        "query": state["query"]
    })

    if not result["valid"]:

        return {
            "status": "error",
            "error": result["error"],
            "validated_query": "",
            "approved_query": ""
        }

    return {
        "status": "valid",
        "query": result["query"],
        "validated_query": result["query"],
        "approved_query": "",
        "error": ""
    }


def human_approval_node(state: SQLAgentState) -> dict:

    decision = interrupt({
        "question": state["question"],
        "query": state["validated_query"],
        "explanation": state.get("explanation", ""),
        "allowed_actions": [
            "approve",
            "edit",
            "reject"
        ]
    })

    if not isinstance(decision, dict):
        return {
            "status": "rejected",
            "answer": "Invalid approval response."
        }

    action = decision.get("action")

    if action == "approve":
        return {
            "status": "approved",
            "approved_query": state["validated_query"]
        }

    if action == "edit":

        edits = state.get("edits", 0) + 1

        if edits > MAX_EDITS:
            return {
                "status": "rejected",
                "answer": "Maximum query edits exceeded."
            }

        new_query = decision.get("query")

        if not isinstance(new_query, str):
            return {
                "status": "rejected",
                "answer": "Invalid edited query."
            }

        return {
            "query": new_query,
            "explanation": "Query modified by reviewer.",
            "validated_query": "",
            "approved_query": "",
            "status": "edited",
            "edits": edits
        }

    return {
        "status": "rejected",
        "approved_query": "",
        "answer": "SQL execution was rejected."
    }


def execute_query(state: SQLAgentState) -> dict:

    query = state.get("approved_query", "")

    if (
        state.get("status") != "approved"
        or not query
        or query != state.get("validated_query")
        or query != state.get("query")
    ):
        return {
            "status": "rejected",
            "answer": "SQL approval verification failed."
        }

    result = execute_sql.invoke({
        "query": query
    })

    if result["status"] != "success":
        return {
            "status": "error",
            "error": result["error"],
            "approved_query": "",
            "result": {}
        }

    # Limit the amount of data stored and sent to the LLM.
    result["rows"] = list(result["rows"])

    while len(json.dumps(
        result, default=str
    ).encode("utf-8")) > MAX_RESULT_BYTES:

        if not result["rows"]:
            return {
                "status": "rejected",
                "answer": "Result exceeds the allowed data size."
            }

        result["rows"].pop()
        result["truncated"] = True

    result["row_count"] = len(result["rows"])

    return {
        "status": "success",
        "result": result,
        "error": ""
    }


def generate_answer(state: SQLAgentState) -> dict:

    result = state["result"]

    context = {
        "question": state["question"],
        "sql_query": state["approved_query"],
        "columns": result["columns"],
        "rows": result["rows"],
        "truncated": result["truncated"]
    }

    messages = [
        SystemMessage(content=ANSWER_SYSTEM_PROMPT),
        HumanMessage(
            content=json.dumps(
                context,
                indent=2,
                default=str
            )
        )
    ]

    try:
        response = llm.invoke(messages)

        answer = response.content

        if not isinstance(answer, str):
            raise ValueError("Invalid answer format")

    except Exception:
        answer = (
            "Query executed successfully. "
            "Please inspect the returned results."
        )

    if result["truncated"]:
        answer += "\n\nNote: Returned results were truncated."

    return {
        "answer": answer
    }


def failure_handler(state: SQLAgentState) -> dict:

    return {
        "status": "error",
        "approved_query": "",
        "answer": (
            "Unable to complete the request after "
            f"{state.get('attempts', 0)} "
            "SQL generation attempts."
        )
    }
