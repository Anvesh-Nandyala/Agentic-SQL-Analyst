import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from .state import SQLGeneration
from langchain_google_genai import ChatGoogleGenerativeAI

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
fallback_model = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash",
    temperature=0,
    max_retries=0
)

fallback_sql_generator = fallback_model.with_structured_output(
    SQLGeneration,
    method="json_schema"
)

llm = llm.with_fallbacks([fallback_model])

sql_generator = sql_generator.with_fallbacks(
    [fallback_sql_generator]
)
