
import streamlit as st
import pandas as pd
import sqlglot
import logging

from uuid import uuid4
from langgraph.types import Command
from langgraph.checkpoint.memory import InMemorySaver
from sqlglot.optimizer.scope import traverse_scope

from sql_backend.tools import (
    list_tables,
    get_schema,
    execute_sql
)

from sql_backend.graph import builder


st.set_page_config(
    page_title="AI SQL Agent",
    page_icon="▲",
    layout="wide"
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATASET_URL = "https://github.com/lerocha/chinook-database"

DATABASE_URL = (
    "https://storage.googleapis.com/"
    "benchmarks-artifacts/chinook/Chinook.db"
)


def get_source_tables(query):

    parsed = sqlglot.parse_one(
        query,
        read="sqlite"
    )

    tables = set()

    for scope in traverse_scope(parsed):

        for source in scope.sources.values():

            if isinstance(source, sqlglot.exp.Table):
                tables.add(source.name)

    return sorted(tables)


if "agent" not in st.session_state:
    st.session_state.agent = builder.compile(
        checkpointer=InMemorySaver()
    )

if "result" not in st.session_state:
    st.session_state.result = None

if "config" not in st.session_state:
    st.session_state.config = None

if "preview" not in st.session_state:
    st.session_state.preview = {}

agent = st.session_state.agent


with st.sidebar:

    st.header("Database Information")

    st.write("**Database:** Chinook")
    st.write("**Database Type:** SQLite")
    st.write("**Domain:** Digital Music Store")
    st.write("**Access:** Read-only")

    st.markdown(
        f"[Original Dataset]({DATASET_URL})"
    )

    st.markdown(
        f"[Download SQLite Database]({DATABASE_URL})"
    )

    st.info(
        "The database contains information about artists, "
        "albums, tracks, genres, playlists and sales."
    )

    st.divider()

    st.header("Explore Database")

    tables = list_tables.invoke({})

    st.metric("Available Tables", len(tables))

    selected_table = st.selectbox(
        "Select a table",
        tables
    )

    schema = get_schema.invoke({
        "table_name": selected_table
    })

    if "error" not in schema:

        with st.expander("Table Schema", expanded=True):

            st.dataframe(
                pd.DataFrame(schema["columns"]),
                hide_index=True,
                use_container_width=True
            )

        if schema["foreign_keys"]:

            with st.expander("Foreign Keys"):

                st.dataframe(
                    pd.DataFrame(schema["foreign_keys"]),
                    hide_index=True,
                    use_container_width=True
                )

        columns = [
            '"' + col["name"].replace('"', '""') + '"'
            for col in schema["columns"]
        ]

        preview_query = (
            f'SELECT {", ".join(columns)} '
            f'FROM "{selected_table}" LIMIT 10'
        )

        with st.expander("Data Preview"):

            st.code(
                preview_query,
                language="sql"
            )

            if st.button(
                "Approve & Preview Table",
                use_container_width=True
            ):

                with st.spinner("Loading records..."):

                    preview = execute_sql.invoke({
                        "query": preview_query
                    })

                    st.session_state.preview[
                        selected_table
                    ] = preview

            preview = st.session_state.preview.get(
                selected_table
            )

            if preview:

                if preview["status"] == "success":

                    preview_df = pd.DataFrame(
                        preview["rows"],
                        columns=preview["columns"]
                    )

                    st.dataframe(
                        preview_df,
                        hide_index=True,
                        use_container_width=True
                    )

                    st.caption(
                        f"Showing {len(preview_df)} records "
                        f"from {selected_table}"
                    )

                else:
                    st.error(preview["error"])

    else:
        st.error(schema["error"])

    st.divider()

    st.header("Example Questions")

    st.markdown("""
    - Which genre generates the highest revenue?
    - Find the top 5 artists by total sales.
    - Calculate monthly revenue for 2013.
    - Which album contains the most tracks?
    - What is the average track price by genre?
    - How many tracks are available?
    """)

    st.divider()

    st.header("Security Features")

    st.markdown("""
    - Read-only database access
    - SQL syntax validation
    - Table and column authorization
    - Human-in-the-loop approval
    - Automatic query correction
    - Query execution timeout
    - Result size limitations
    """)

    st.divider()

    st.caption(
        "Powered by Groq, LangGraph and SQLGlot"
    )


st.title("AI SQL Data Analyst")

st.caption(
    "Groq | LangGraph | SQLite | Human-in-the-loop"
)

st.markdown(
    "Ask questions in natural language, review generated SQL "
    "and explore your database through an agentic AI workflow."
)

st.divider()


question = st.text_area(
    "Enter your question",
    placeholder="Which genre generates the highest revenue?",
    max_chars=4000,
    height=100
)

col_generate, col_reset = st.columns([4, 1])

with col_generate:

    generate = st.button(
        "Ask AI Analyst",
        type="primary",
        use_container_width=True
    )

with col_reset:

    reset = st.button(
        "Reset",
        use_container_width=True
    )


if reset:

    st.session_state.agent = builder.compile(
        checkpointer=InMemorySaver()
    )

    st.session_state.result = None
    st.session_state.config = None

    st.rerun()


if generate:

    if not question.strip():

        st.warning("Please enter a question.")

    else:

        st.session_state.config = {
            "configurable": {
                "thread_id": str(uuid4())
            },
            "recursion_limit": 50
        }

        st.session_state.result = None

        try:

            with st.spinner(
                "Analyzing database and generating SQL..."
            ):

                st.session_state.result = agent.invoke(
                    {
                        "question": question
                    },
                    config=st.session_state.config
                )

        except Exception:

            logger.exception("Agent execution failed")

            st.error(
                "Unable to process the request. "
                "Please try again."
            )


result = st.session_state.result


if result is not None:

    interrupts = result.get("__interrupt__", [])

    @st.dialog("Human Approval Required", width="large", dismissible=False)
    def approval_popup(interrupts):

        approval = interrupts[0].value

        st.divider()


        st.warning(
            "Review the generated SQL before executing it."
        )

        st.write(
            "**Question:**",
            approval.get("question", "")
        )

        st.markdown("**Generated SQL**")

        st.code(
            approval["query"],
            language="sql"
        )

        st.markdown("**Query Explanation**")

        st.info(
            approval.get("explanation", "")
        )

        try:

            source_tables = get_source_tables(
                approval["query"]
            )

            st.markdown("**Referenced Tables**")

            if source_tables:

                st.markdown(
                    " · ".join(
                        f"`{table}`"
                        for table in source_tables
                    )
                )

            else:
                st.caption("No database tables referenced.")

        except sqlglot.errors.SqlglotError:

            st.warning(
                "Unable to identify referenced tables."
            )

        edited_query = st.text_area(
            "Modify SQL if required",
            value=approval["query"],
            height=200,
            key=(
                f"edit_{st.session_state.config['configurable']['thread_id']}"
                f"_{interrupts[0].id}"
            )
        )

        col1, col2, col3 = st.columns(3)

        decision = None

        if col1.button(
            "Approve & Execute",
            type="primary",
            use_container_width=True,
            disabled=edited_query != approval["query"]
        ):

            decision = {
                "action": "approve"
            }

        if col2.button(
            "Submit Edited SQL",
            use_container_width=True,
            disabled=(
                not edited_query.strip()
                or edited_query == approval["query"]
            )
        ):

            decision = {
                "action": "edit",
                "query": edited_query
            }

        if col3.button(
            "Reject",
            use_container_width=True
        ):

            decision = {
                "action": "reject"
            }

        if edited_query != approval["query"]:

            st.caption(
                "Modified SQL must be validated and approved again."
            )

        if decision is not None:

            try:

                with st.spinner(
                    "Processing your decision..."
                ):

                    st.session_state.result = agent.invoke(
                        Command(
                            resume=decision
                        ),
                        config=st.session_state.config
                    )

                st.rerun()

            except Exception:

                logger.exception("Approval processing failed")

                st.session_state.result = None
                st.session_state.config = None

                st.error(
                    "Unable to process the decision. "
                    "Please start a new request."
                )

    if interrupts:
        approval_popup(interrupts)

    else:

        st.divider()

        status = result.get("status")

        if status == "success":

            st.success(
                "SQL query executed successfully."
            )

            data = result["result"]

            df = pd.DataFrame(
                data["rows"],
                columns=data["columns"]
            )

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Rows Returned",
                data["row_count"]
            )

            col2.metric(
                "Execution Time",
                f"{data['execution_time']:.3f}s"
            )

            col3.metric(
                "SQL Attempts",
                result.get("attempts", 0)
            )

            st.subheader("Answer")

            st.write(
                result.get("answer", "")
            )

            tab1, tab2, tab3, tab4 = st.tabs([
                "Query Results",
                "Executed SQL",
                "Source Tables",
                "Execution Details"
            ])

            with tab1:

                st.dataframe(
                    df,
                    hide_index=True,
                    use_container_width=True
                )

                if data["truncated"]:

                    st.warning(
                        "Results were truncated due to "
                        "the configured limits."
                    )

                if df.empty:

                    st.info(
                        "No matching records were found."
                    )

                st.download_button(
                    "Download Results CSV",
                    data=df.to_csv(index=False),
                    file_name="query_results.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            with tab2:

                st.code(
                    result["approved_query"],
                    language="sql"
                )

                st.download_button(
                    "Download SQL Query",
                    data=result["approved_query"],
                    file_name="query.sql",
                    mime="text/plain",
                    use_container_width=True
                )

            with tab3:

                st.subheader("Database Source")

                st.write("**Dataset:** Chinook")
                st.write("**Database Engine:** SQLite")
                st.write("**Domain:** Digital Music Store")

                st.markdown(
                    f"[Original Dataset Repository]({DATASET_URL})"
                )

                st.markdown(
                    f"[Download Database]({DATABASE_URL})"
                )

                st.divider()

                st.subheader("Referenced Source Tables")

                try:

                    source_tables = get_source_tables(
                        result["approved_query"]
                    )

                    st.metric(
                        "Tables Referenced",
                        len(source_tables)
                    )

                    authorized_tables = {
                        table.lower(): table
                        for table in tables
                    }

                    if not source_tables:

                        st.info(
                            "This query does not reference "
                            "any database tables."
                        )

                    for table_name in source_tables:

                        with st.expander(
                            f"Table: {table_name}"
                        ):

                            canonical_name = (
                                authorized_tables.get(
                                    table_name.lower()
                                )
                            )

                            if canonical_name is None:

                                st.warning(
                                    "Table schema is unavailable."
                                )

                                continue

                            source_schema = get_schema.invoke({
                                "table_name": canonical_name
                            })

                            if "error" not in source_schema:

                                st.markdown("**Columns**")

                                st.dataframe(
                                    pd.DataFrame(
                                        source_schema["columns"]
                                    ),
                                    hide_index=True,
                                    use_container_width=True
                                )

                                if source_schema["foreign_keys"]:

                                    st.markdown("**Foreign Keys**")

                                    st.dataframe(
                                        pd.DataFrame(
                                            source_schema[
                                                "foreign_keys"
                                            ]
                                        ),
                                        hide_index=True,
                                        use_container_width=True
                                    )

                            else:

                                st.error(
                                    source_schema["error"]
                                )

                except sqlglot.errors.SqlglotError:

                    st.warning(
                        "Unable to identify source tables."
                    )

            with tab4:

                st.subheader("Execution Metadata")

                st.json({
                    "status": status,
                    "model": "openai/gpt-oss-120b",
                    "provider": "Groq",
                    "database": "SQLite",
                    "sql_attempts": result.get(
                        "attempts", 0
                    ),
                    "human_edits": result.get(
                        "edits", 0
                    ),
                    "rows_returned": data["row_count"],
                    "execution_time_seconds": (
                        data["execution_time"]
                    ),
                    "truncated": data["truncated"],
                    "human_approved": True
                })

                st.subheader("Security Checks")

                st.markdown("""
                - SQL validation completed
                - Database permissions enforced
                - Human approval received
                - Read-only execution completed
                - Result limits enforced
                """)
        elif status == "conversation":
            st.markdown(
                result.get("answer", "")
            )
            
        elif status == "metadata":

            st.success("Database schema retrieved successfully.")

            st.markdown(
                result.get("answer", "")
            )

            st.info(
                "This answer was generated using the authorized "
                "database schema. No analytical SQL query was required."
            )

            st.markdown(
                f"[Dataset Source]({DATASET_URL})"
            )

        elif status == "rejected":

            st.warning(
                result.get(
                    "answer",
                    "Request rejected."
                )
            )

        elif status == "clarification":

            st.info(
                result.get(
                    "answer",
                    "Please clarify your question."
                )
            )

        elif status == "error":

            st.error(
                result.get(
                    "answer",
                    "Query processing failed."
                )
            )

        else:

            st.write(
                result.get("answer", "")
            )


st.divider()

st.caption(
    "AI SQL Data Analyst | Agentic AI | "
    "LangGraph | Groq | Human-in-the-loop"
)
