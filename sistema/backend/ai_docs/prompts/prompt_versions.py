"""Versionamento e carregamento dos prompts do Assistente GAFIA."""

from pathlib import Path


PROMPT_VERSION = "v1.0-parte7"
_PROMPTS_DIR = Path(__file__).resolve().parent


def load_router_system_prompt() -> str:
    return (_PROMPTS_DIR / "router_system_prompt.txt").read_text(encoding="utf-8").strip()


def load_response_system_prompt() -> str:
    return (_PROMPTS_DIR / "response_system_prompt.txt").read_text(encoding="utf-8").strip()
