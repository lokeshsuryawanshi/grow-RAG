"""Build-time step: download the embedding model into the project cache (HF_HOME)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import embedding

embedding.embed_texts(["warm up"])
print("embedding model cached")
