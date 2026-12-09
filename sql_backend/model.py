import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from .state import SQLGeneration

load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    raise ValueError("GROQ_API_KEY is missing")


llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0,
    max_tokens=2048,
    timeout=60,
    max_retries=1
)


sql_generator = llm.with_structured_output(
    SQLGeneration,
    method="json_schema",
    strict=True
)
