from threading import Lock
_model_lock = Lock()
import logging
from typing import List

from app.config import settings

logger = logging.getLogger(__name__)

# Lazy loaded model instance
_model_instance = None

def get_embedding_model():
    """
    Lazily loads the SentenceTransformer model once per process.
    Forces CPU inference to avoid unnecessary GPU dependencies during development.
    The import itself is lazy so the API can boot without the heavy ML stack;
    embedding-dependent features fail gracefully if it is unavailable.
    """
    global _model_instance
    if _model_instance is not None:
        return _model_instance
    with _model_lock:
        if _model_instance is not None:
            return _model_instance
        from sentence_transformers import SentenceTransformer  # heavy — imported on demand
        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        device = "cpu"
        _model_instance = SentenceTransformer(settings.EMBEDDING_MODEL, device=device)
    return _model_instance

def build_resource_embedding_text(resource, skill_names: List[str]) -> str:
    """
    Deterministically constructs the text representation of a resource for embedding.
    """
    parts = []
    
    if resource.title:
        parts.append(f"Title: {resource.title.strip()}")
        
    if resource.resource_type:
        parts.append(f"Type: {resource.resource_type.strip()}")
        
    if resource.provider:
        parts.append(f"Provider: {resource.provider.strip()}")
        
    if resource.description:
        parts.append(f"Description: {resource.description.strip()}")
        
    if skill_names:
        # Sort skills for deterministic output
        sorted_skills = sorted([s.strip() for s in skill_names])
        parts.append(f"Skills: {', '.join(sorted_skills)}")
        
    return "\n".join(parts)

def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Generates vector embeddings for a list of texts using SentenceTransformers in a batch.
    Validates that the returned embeddings match the configured dimension.
    """
    if not texts:
        return []

    try:
        model = get_embedding_model()
        # Encode returns a numpy array or tensor depending on arguments.
        # convert_to_numpy=True is default, but we'll ensure it's a list of floats.
        embeddings = model.encode(texts, batch_size=32, show_progress_bar=False, convert_to_numpy=True)
    except Exception as e:
        logger.error("Error generating local embeddings.", exc_info=True)
        raise RuntimeError(f"Embedding provider failure: {str(e)}")

    results = []
    for embedding in embeddings:
        vec = embedding.tolist()
        if len(vec) != settings.EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"Expected embedding dimension {settings.EMBEDDING_DIMENSIONS}, "
                f"but got {len(vec)}."
            )
        results.append(vec)

    return results

def generate_embedding(text: str) -> List[float]:
    """
    Generates a vector embedding for the given text using local model.
    Validates that the returned embedding matches the configured dimension.
    """
    if not text or not text.strip():
        raise ValueError("Cannot generate embedding for empty text.")
    
    return generate_embeddings([text])[0]

def generate_query_embedding(query_text: str) -> List[float]:
    """
    Generates a vector embedding for a retrieval query.
    Optionally prepends an instruction optimized for the BGE model.
    """
    if getattr(settings, "BGE_QUERY_INSTRUCTION_ENABLED", True):
        # BGE recommended instruction for short query to passage retrieval
        formatted_query = f"Represent this sentence for searching relevant passages: {query_text}"
    else:
        formatted_query = query_text
        
    return generate_embedding(formatted_query)
