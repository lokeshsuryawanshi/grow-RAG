"""Central configuration for the HDFC MF FAQ assistant."""
import os
from pathlib import Path

ROOT = Path(__file__).parent
os.environ.setdefault("HF_HOME", str(ROOT / ".hf_cache"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CHUNKS_DIR = DATA_DIR / "chunks"
CHROMA_DIR = DATA_DIR / "chroma"
MODEL_DIR = ROOT / ".model_cache"                  # download cache (git-ignored), only used if models/ is missing
MODEL_LOCAL_DIR = ROOT / "models" / "all-MiniLM-L6-v2"  # committed copy of the ONNX model: no download at deploy or runtime

# --- Corpus -----------------------------------------------------------------
SOURCES_DIR = ROOT / "sources"
MANIFEST = SOURCES_DIR / "manifest.csv"
INDEX_DIR = DATA_DIR / "index"
FACTS_FILE = DATA_DIR / "facts.json"

# The 4 schemes in scope (Direct plans). `name` is the display name.
SCHEMES = [
    {"slug": "large-cap", "name": "HDFC Large Cap Fund", "category": "Large Cap",
     "aliases": ["large cap", "largecap", "large-cap"], "factsheet_pages": [11, 12]},
    {"slug": "flexi-cap", "name": "HDFC Flexi Cap Fund", "category": "Flexi Cap",
     "aliases": ["flexi cap", "flexicap", "flexi", "flexi-cap"], "factsheet_pages": [7, 8]},
    {"slug": "elss", "name": "HDFC ELSS Tax Saver Fund", "category": "ELSS",
     "aliases": ["elss", "tax saver", "taxsaver", "tax saving"], "factsheet_pages": [69, 70]},
    {"slug": "mid-cap", "name": "HDFC Mid Cap Fund", "category": "Mid Cap",
     "aliases": ["mid cap", "midcap", "mid-cap"], "factsheet_pages": [13, 14]},
]
SCHEME_BY_SLUG = {s["slug"]: s for s in SCHEMES}

# Loading
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
REQUEST_TIMEOUT = 60

# Chunking
CHUNK_MAX_CHARS = 900      # ~220 tokens; fits the 256-token embedding window
CHUNK_OVERLAP_CHARS = 150
CHUNKS_FILE = CHUNKS_DIR / "chunks.jsonl"

# Embedding / vector store
EMBED_MODEL = "all-MiniLM-L6-v2"  # served through ONNX Runtime
COLLECTION = "mf_faq"

# Retrieval
TOP_K = 4
MIN_SIMILARITY = 0.25      # cosine similarity; below this => "no result"

# Generation
LLM_MODEL_DEFAULT = "openai/gpt-oss-120b"     # eval: 30/30, ~0.5 s to first token
LLM_FALLBACK_MODEL = "openai/gpt-oss-20b"
MAX_ANSWER_SENTENCES = 3

# Educational / factsheet links used by guardrails (official public pages)
EDUCATION_LINK = "https://investor.sebi.gov.in/"
EDUCATION_LABEL = "SEBI Investor Education"
FACTSHEET_LINK = "https://www.hdfcfund.com/mutual-funds/factsheets"
FACTSHEET_LABEL = "HDFC Mutual Fund factsheets"
