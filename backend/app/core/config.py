import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
if LLM_PROVIDER == "gemini":
    # Google's OpenAI-compatible endpoint takes the same requests, so the reader and the writer are unchanged:
    # the three names below then hold Gemini's key, model and address (GEMINI_API_KEY, GEMINI_MODEL in .env).
    OPENROUTER_API_KEY = os.getenv("GEMINI_API_KEY", "").strip() or None
    OPENROUTER_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash"
    OPENROUTER_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
else:
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
    OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
# Some parts of a request only OpenRouter understands (its headers, usage and provider settings): sent only there.
ON_OPENROUTER = LLM_PROVIDER == "openrouter"
LLM_HEADERS = {"HTTP-Referer": "http://localhost:5173", "X-Title": "NBAmeetsdata"} if ON_OPENROUTER else {}
# Gemini Flash thinks before it answers, and the thinking counts against max_tokens: by default it took 22 s and used
# all 800 tokens of an answer, which came back cut off. "minimal" answered whole in about 5 s (2026-12-16 check).
LLM_EXTRA = {} if ON_OPENROUTER else {"reasoning_effort": os.getenv("GEMINI_REASONING", "minimal").strip() or "minimal"}
# The name of a Sentence Transformers model, or of a folder in backend/models made by training/.
# Changing it means running scripts/build_rag_index.py again.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip()
LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "45"))  # then the answer is made without the model
# The seasons, and the one the site opens on, are in app/core/scope.py (SEASONS, CURRENT_SEASON).

# "llm": with a key, a language model reads questions into a StatQuery; "rules": the word-matching reader only.
QUESTION_READER = os.getenv("QUESTION_READER", "llm").strip().lower()
# Marks logged questions and feedback, e.g. "study" while other people use the site; "local" otherwise.
ASK_LOG_SOURCE = os.getenv("ASK_LOG_SOURCE", "local").strip() or "local"

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not set")

if LLM_PROVIDER not in ("openrouter", "gemini"):
    raise RuntimeError("LLM_PROVIDER must be 'openrouter' or 'gemini'")


# Set COOKIE_SECURE=true when the site is served over HTTPS.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"
