
import streamlit as st
import pandas as pd

from uuid import uuid4
from langgraph.types import Command
from langgraph.checkpoint.memory import InMemorySaver

from sql_backend.graph import builder

st.set_page_config(
    page_title="AI SQL Agent",
    page_icon="⎄",
    layout="wide"
)

st.title("AI SQL Data Analyst")
st.caption("Groq | LangGraph | SQLite")

if "agent" not in st.session_state:
    st.session_state.agent = builder.compile(
        checkpointer=InMemorySaver()
    )

if "result" not in st.session_state:
    st.session_state.result = None

if "config" not in st.session_state:
    st.session_state.config = None

agent = st.session_state.agent

question = st.text_area(
    "Enter your question",
    placeholder="Which genre generates the highest revenue?",
    max_chars=4000
)

if st.button("Generate SQL", type="primary"):

    if not question.strip():
        st.warning("Enter a question.")

    else:
        st.session_state.config = {
            "configurable": {
                "thread_id": str(uuid4())
            },
            "recursion_limit": 50
        }

        st.session_state.result = None

        try:
            with st.spinner("Generating and validating SQL..."):
                st.session_state.result = agent.invoke(
                    {"question": question},
                    config=st.session_state.config
                )

        except Exception:
            st.error("Unable to process the request.")

result = st.session_state.result

if result is not None:

    interrupts = result.get("__interrupt__", [])

    if interrupts:

        approval = interrupts[0].value

        st.subheader("Human Approval Required")

        st.code(approval["query"], language="sql")

        st.info(approval.get("explanation", ""))

        edited_query = st.text_area(
            "Modify SQL if required",
            value=approval["query"],
            key=str(interrupts[0].id)
        )

        col1, col2, col3 = st.columns(3)

        decision = None

        if col1.button("Approve", type="primary"):
            decision = {"action": "approve"}

        if col2.button("Submit Edited SQL"):
            decision = {
                "action": "edit",
                "query": edited_query
            }

        if col3.button("Reject"):
            decision = {"action": "reject"}

        if decision is not None:

            try:
                with st.spinner("Processing decision..."):
                    st.session_state.result = agent.invoke(
                        Command(resume=decision),
                        config=st.session_state.config
                    )

                st.rerun()

            except Exception:
                st.error("Unable to process the decision.")

    else:

        st.subheader("Answer")
        st.write(result.get("answer", ""))

        if result.get("status") == "success":

            data = result["result"]

            df = pd.DataFrame(
                data["rows"],
                columns=data["columns"]
            )

            st.subheader("Query Results")
            st.dataframe(df, use_container_width=True)

            col1, col2 = st.columns(2)

            col1.metric(
                "Rows Returned",
                data["row_count"]
            )

            col2.metric(
                "Execution Time",
                f"{data['execution_time']:.3f}s"
            )

            st.subheader("Executed SQL")

            st.code(
                result["approved_query"],
                language="sql"
            )

            if data["truncated"]:
                st.warning("Results were truncated.")

            st.download_button(
                "Download CSV",
                df.to_csv(index=False),
                file_name="results.csv",
                mime="text/csv"
            )

        elif result.get("status") == "rejected":
            st.warning("Request rejected.")

        elif result.get("status") == "error":
            st.error("Query processing failed.")
