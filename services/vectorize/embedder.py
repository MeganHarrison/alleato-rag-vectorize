"""
Enhanced embedder module for generating high-quality embeddings.
"""

import os
import asyncio
import logging
from typing import List, Optional
import openai
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

class OpenAIEmbedder:
    """OpenAI embeddings service."""
    
    def __init__(self, model: str = "text-embedding-3-large"):
        self.client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model
        self.embedding_dimension = 1536  # For text-embedding-3-large
        
    async def embed_texts(self, texts: List[str], batch_size: int = 50) -> List[List[float]]:
        """Generate embeddings for a list of texts."""
        if not texts:
            return []
        
        try:
            all_embeddings = []
            
            # Process in batches to avoid API limits
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                
                response = await self.client.embeddings.create(
                    model=self.model,
                    input=batch
                )
                
                batch_embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(batch_embeddings)
                
                # Small delay to avoid rate limiting
                if i + batch_size < len(texts):
                    await asyncio.sleep(0.1)
            
            return all_embeddings
            
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise e
    
    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        embeddings = await self.embed_texts([text])
        return embeddings[0] if embeddings else []

def create_embedder(model: str = "text-embedding-3-large") -> OpenAIEmbedder:
    """Create an embedder instance."""
    return OpenAIEmbedder(model=model)
