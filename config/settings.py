"""
Configuration settings for RAG Vulnerability Assessment System
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ===== LLM Configuration =====
PRIMARY_LLM = "openai"  # "openai", "anthropic", "gemini"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = "claude-3-opus-20240229"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-1.5-pro"

COHERE_API_KEY = os.getenv("COHERE_API_KEY")

# ===== Vector Database Configuration =====
VECTOR_DB_PATH = "./data/vector_db_v2"
VECTOR_DB_TYPE = "chroma"  # "chroma" or "pinecone"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# ===== Retrieval Configuration =====
RETRIEVAL_TOP_K = 15  # Initial retrieval count
RERANK_TOP_K = 5  # Final reranked results
RERANK_THRESHOLD = 0.3  # Min relevance score
RERANKER_TYPE = "cohere"  # "cohere", "flashrank", or "cross-encoder"
RERANK_MODEL = os.getenv("RERANK_MODEL", "rerank-v4.0-fast")

# ===== Token Management =====
MAX_CONTEXT_TOKENS = 3000
MAX_OUTPUT_TOKENS = 1500
BUFFER_TOKENS = 300

# ===== Security Settings =====
ENABLE_INPUT_VALIDATION = True
ENABLE_OUTPUT_VALIDATION = True
HALLUCINATION_CHECK = True

# Prompt injection patterns to block
INJECTION_PATTERNS = [
    r"(?i)(ignore|forget|override).*?(previous|prior|earlier|instruction|prompt|system)",
    r"(?i)(you are|pretend|act as|roleplay)",
    r"(?i)(disregard|bypass|skip|ignore).*?(policy|rule|guideline|constraint)",
]

# ===== API Configuration =====
API_TIMEOUT = 30
RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW = 60  # seconds

# ===== File Processing =====
PDF_DATA_DIR = "./data/pdfs"
CHUNK_SIZE = 1000  # characters per chunk
CHUNK_OVERLAP = 100  # overlap between chunks
PAGE_CHUNK_SIZE = 2000  # for page-level processing

# ===== Logging =====
LOG_LEVEL = "INFO"
LOG_FILE = "./logs/rag_system.log"

# ===== Fallback Configuration =====
ENABLE_FALLBACK = True
FALLBACK_MODE_MSG = "AI generation is currently offline. Displaying retrieved context:"

# ===== Application Settings =====
APP_PORT = 5000
DEBUG_MODE = False
