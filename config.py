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
MODEL_DIR = ROOT / ".model_cache"

# The ONLY pages that may be ingested (PRD section 4). No link following.
SOURCES = [
    {
        "slug": "hdfc-amc-overview",
        "scheme": "HDFC Mutual Fund (AMC overview)",
        "category": "AMC",
        "url": "https://groww.in/mutual-funds/amc/hdfc-mutual-funds",
        "aliases": ["amc", "hdfc mutual fund", "hdfc amc"],
    },
    {
        "slug": "hdfc-large-cap",
        "scheme": "HDFC Large Cap Fund Direct Growth",
        "category": "Large Cap",
        "url": "https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth",
        "aliases": ["large cap", "largecap"],
    },
    {
        "slug": "hdfc-flexi-cap",
        "scheme": "HDFC Flexi Cap Direct Plan Growth",
        "category": "Flexi Cap",
        "url": "https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth",
        "aliases": ["flexi cap", "flexicap", "flexi"],
    },
    {
        "slug": "hdfc-elss-tax-saver",
        "scheme": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
        "category": "ELSS",
        "url": "https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth",
        "aliases": ["elss", "tax saver"],
    },
    {
        "slug": "hdfc-mid-cap",
        "scheme": "HDFC Mid Cap Fund Direct Growth",
        "category": "Mid Cap",
        "url": "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        "aliases": ["mid cap", "midcap"],
    },
]

ALLOWED_URLS = {s["url"] for s in SOURCES}

# Loading
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
REQUEST_TIMEOUT = 30

# Chunking
CHUNK_MAX_CHARS = 900      # ~220 tokens; fits all-MiniLM-L6-v2's 256-token window
CHUNK_OVERLAP_CHARS = 150
CHUNKS_FILE = CHUNKS_DIR / "chunks.jsonl"

# Embedding / vector store
EMBED_MODEL = "all-MiniLM-L6-v2"  # served through ONNX Runtime
COLLECTION = "mf_faq"

# Retrieval
TOP_K = 4
MIN_SIMILARITY = 0.25      # cosine similarity; below this => "no result"

# Generation
GROQ_MODEL_DEFAULT = "qwen/qwen3.8-27b"
MAX_ANSWER_SENTENCES = 3

# Educational / factsheet links used by guardrails (official public pages)
EDUCATION_LINK = "https://investor.sebi.gov.in/"
EDUCATION_LABEL = "SEBI Investor Education"
FACTSHEET_LINK = "https://www.hdfcfund.com/mutual-funds/factsheets"
FACTSHEET_LABEL = "HDFC Mutual Fund factsheets"
