import os
from pathlib import Path
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent.parent
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR.parent / ".env.local")
    load_dotenv(BASE_DIR.parent / ".env")
except ImportError:
    pass
IS_VERCEL = bool(os.getenv("VERCEL"))
WRITABLE_ROOT = Path("/tmp/aegisqa") if IS_VERCEL else BASE_DIR
STORAGE_DIR = WRITABLE_ROOT / "storage"
ARTIFACTS_DIR = STORAGE_DIR / "artifacts"
REPORTS_DIR = STORAGE_DIR / "reports"
LOGS_DIR = WRITABLE_ROOT / "logs"

for directory in (STORAGE_DIR, ARTIFACTS_DIR, REPORTS_DIR, LOGS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

class Settings(BaseModel):
    PROJECT_NAME: str = "AI Web QA Platform"
    VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    
    # Database (Neon PostgreSQL via DATABASE_URL, or local SQLite fallback)
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'qa_platform.db'}")
    
    # Storage Paths
    BASE_DIR: Path = BASE_DIR
    STORAGE_DIR: Path = STORAGE_DIR
    ARTIFACTS_DIR: Path = ARTIFACTS_DIR
    REPORTS_DIR: Path = REPORTS_DIR
    LOGS_DIR: Path = LOGS_DIR
    
    # Logging & Retention
    LOG_RETENTION_DAYS: int = 7
    LOG_BATCH_SIZE: int = 500
    LOG_FLUSH_INTERVAL_SECONDS: float = 0.25
    LOG_QUEUE_MAXSIZE: int = 50000
    
    # Crawler Guardrails
    DEFAULT_MAX_PAGES: int = 50
    DEFAULT_MAX_DEPTH: int = 4
    CRAWL_TIMEOUT_SECONDS: int = 20
    STEP_TIMEOUT_MS: int = 5000
    TEST_TIMEOUT_MS: int = 30000
    
    # Local AI / Free Cloud LLM Configuration
    # Supports any OpenAI-compatible free API (Groq, Gemini, OpenRouter) via LLM_API_URL + LLM_API_KEY
    LLM_API_URL: str = os.getenv("LLM_API_URL", "https://api.groq.com/openai/v1/chat/completions")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
    LOCAL_AI_ENDPOINT: str = os.getenv("LOCAL_AI_ENDPOINT", "http://localhost:11434/api/generate")
    LOCAL_AI_MODEL: str = os.getenv("LOCAL_AI_MODEL", "mistral")
    USE_LOCAL_AI: bool = True
    
    # Execution & Daily Quotas
    DAILY_AUDIT_LIMIT: int = 10

settings = Settings()
