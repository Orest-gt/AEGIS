"""
AEGIS Backend — Sentence Transformers (Local)
=============================================
Wrapper for Sentence Transformers embeddings.
Supports text, images, audio, and video embeddings (v5.4+).
"""

import logging
from typing import List, Dict, Optional, Union
from pathlib import Path

from core.utils.retry import retry

logger = logging.getLogger("aegis.core.backends.embeddings")


class EmbeddingsBackend:
    """Wrapper for Sentence Transformers embeddings."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu",
    ):
        """
        Initialize Embeddings backend.
        
        Args:
            model_name: Hugging Face model name or local path
            device: Device to run on ("cpu", "cuda", "mps")
        """
        self.model_name = model_name
        self.device = device
        self._model = None
        self._load_model()

    def _load_model(self) -> None:
        """Load the Sentence Transformers model."""
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name, device=self.device)
            logger.info("Loaded embeddings model: %s on %s", self.model_name, self.device)
        except ImportError:
            logger.error(
                "sentence-transformers not installed. Install with: pip install sentence-transformers"
            )
            self._model = None
        except Exception as e:
            logger.error("Failed to load embeddings model: %s", e)
            self._model = None

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(RuntimeError, Exception))
    def encode_text(
        self,
        texts: Union[str, List[str]],
        batch_size: int = 32,
        normalize: bool = True,
    ) -> List[List[float]]:
        """
        Encode text(s) into embeddings.
        
        Args:
            texts: Single text or list of texts
            batch_size: Batch size for encoding
            normalize: Normalize embeddings to unit length
            
        Returns:
            List of embedding vectors
        """
        if self._model is None:
            raise RuntimeError("Embeddings model not loaded")

        if isinstance(texts, str):
            texts = [texts]

        embeddings = self._model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=normalize,
            show_progress_bar=False,
        )

        return embeddings.tolist()

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(RuntimeError, Exception))
    def encode_image(
        self,
        image_paths: Union[str, List[str]],
        batch_size: int = 32,
        normalize: bool = True,
    ) -> List[List[float]]:
        """
        Encode image(s) into embeddings (requires multimodal model).
        
        Args:
            image_paths: Single image path or list of paths
            batch_size: Batch size for encoding
            normalize: Normalize embeddings to unit length
            
        Returns:
            List of embedding vectors
        """
        if self._model is None:
            raise RuntimeError("Embeddings model not loaded")

        if isinstance(image_paths, str):
            image_paths = [image_paths]

        # Load images
        from PIL import Image
        images = []
        for img_path in image_paths:
            path = Path(img_path)
            if path.exists():
                images.append(Image.open(path))
            else:
                logger.warning("Image not found: %s", img_path)

        if not images:
            return []

        embeddings = self._model.encode(
            images,
            batch_size=batch_size,
            normalize_embeddings=normalize,
            show_progress_bar=False,
        )

        return embeddings.tolist()

    def compute_similarity(
        self,
        embedding1: List[float],
        embedding2: List[float],
    ) -> float:
        """
        Compute cosine similarity between two embeddings.
        
        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector
            
        Returns:
            Cosine similarity score (0-1)
        """
        import numpy as np

        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(RuntimeError, Exception))
    def search(
        self,
        query: str,
        documents: List[str],
        top_k: int = 5,
    ) -> List[Dict[str, Union[str, float]]]:
        """
        Semantic search for most similar documents.
        
        Args:
            query: Query text
            documents: List of documents to search
            top_k: Number of top results to return
            
        Returns:
            List of dictionaries with document, score, and index
        """
        if self._model is None:
            raise RuntimeError("Embeddings model not loaded")

        # Encode query and documents
        query_embedding = self.encode_text(query, batch_size=1)[0]
        doc_embeddings = self.encode_text(documents)

        # Compute similarities
        similarities = []
        for i, doc_emb in enumerate(doc_embeddings):
            score = self.compute_similarity(query_embedding, doc_emb)
            similarities.append({
                "document": documents[i],
                "score": score,
                "index": i,
            })

        # Sort by score and return top_k
        similarities.sort(key=lambda x: x["score"], reverse=True)
        return similarities[:top_k]

    def get_embedding_dim(self) -> int:
        """Get the dimension of the embedding vectors."""
        if self._model is None:
            return 0
        return self._model.get_sentence_embedding_dimension()
