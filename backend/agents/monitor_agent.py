import json
from crewai import Agent, Task
from config_llm import gemini_llm
from tools import load_csv_and_process_windows, detect_suspicious_patterns

monitor_agent = Agent(
    role="Monitor Agent",
    goal="Load market data in sliding windows and detect spoofing/layering patterns",
    backstory=(
        "Expert surveillance analyst scanning order book data in 25-row windows. "
        "Detects suspicious order submission and cancellation patterns that indicate market manipulation."
    ),
    tools=[load_csv_and_process_windows, detect_suspicious_patterns],
    llm=gemini_llm,
    verbose=True
)

monitor_task = Task(
    description=(
        "Load the CSV dataset and process it in 25-row sliding windows. "
        "For each window, apply spoofing and layering detection rules. "
        "Return flagged windows with pattern type, suspicious indices, and confidence scores."
    ),
    expected_output=(
        "JSON with flagged_windows array containing window_id, start_idx, end_idx, "
        "pattern (spoofing/layering), suspicious_indices, and confidence"
    ),
    agent=monitor_agent
)
