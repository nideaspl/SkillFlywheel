"""Local-first reusable workflow registry."""

from dotenv import load_dotenv

from .contracts import WorkflowSpec

load_dotenv()

__all__ = ["WorkflowSpec"]
