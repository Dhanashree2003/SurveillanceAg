import os
from dotenv import load_dotenv
from crewai import LLM

load_dotenv()

gemini_llm = LLM(
    model="gemini-2.0-flash",
    api_key=os.getenv("GOOGLE_API_KEY"),
    temperature=0.5
)
