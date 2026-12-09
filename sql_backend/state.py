from typing import TypedDict, Literal, Any
from pydantic import BaseModel, ConfigDict, Field


class SQLAgentState(TypedDict, total=False):

    question: str
    schema: dict[str, Any]

    query: str
    validated_query: str
    approved_query: str

    explanation: str
    error: str

    attempts: int
    edits: int

    result: dict[str, Any]
    answer: str

    status: Literal[
        "pending",
        "generated",
        "valid",
        "approved",
        "edited",
        "rejected",
        "error",
        "clarification",
        "success"
    ]


class SQLGeneration(BaseModel):

    model_config = ConfigDict(extra="forbid")

    action: Literal["query", "clarify", "refuse"]

    query: str = Field(
        description="SQLite query or empty string"
    )

    explanation: str = Field(
        description="Brief explanation of the query"
    )

    message: str = Field(
        description="Clarification or refusal message"
    )
