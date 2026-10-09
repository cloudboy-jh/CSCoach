"""Load project-local credentials without overriding an existing environment."""
from pathlib import Path

from dotenv import load_dotenv


def load_environment():
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
