from crewai_tools import tool
import pandas as pd

@tool("CSV Loader Tool")
def load_csv(path: str):
    """Loads a CSV dataset and returns rows as list of dicts."""
    df = pd.read_csv(path)
    return df.to_dict(orient="records")
