"""
Advanced retrieval pipeline with vector search and reranking (Retrieve & Rerank)
"""
import logging
from typing import List, Dict, Optional
from config.settings import (
    RETRIEVAL_TOP_K, RERANK_TOP_K, RERANK_THRESHOLD, RERANKER_TYPE, RERANK_MODEL
)
import cohere

logger = logging.getLogger(__name__)


class RetrievalPipeline:
    """Retrieve & Rerank pipeline for precision and recall optimization"""
    
    def __init__(self, vector_store, cohere_api_key: Optional[str] = None):
        self.vector_store = vector_store
        self.cohere_client = None
        
        if RERANKER_TYPE == "cohere" and cohere_api_key:
            self.cohere_client = cohere.Client(cohere_api_key)
        
    def retrieve_initial(self, query: str, top_k: int = RETRIEVAL_TOP_K) -> List[Dict]:
        """Phase 1: Fast vector search for recall (retrieve many candidates)"""
        logger.info(f"Retrieving top {top_k} candidates for query: {query}")
        search_result = self.vector_store.search(query, top_k=top_k)
        
        if search_result["status"] != "success":
            logger.error(f"Retrieval failed: {search_result}")
            return []
        
        return search_result.get("results", [])
    
    def rerank_results(self, query: str, candidates: List[Dict]) -> List[Dict]:
        """Phase 2: Precision filtering using reranker (crossencoder/cohere)"""
        if not candidates:
            return []
        
        if self.cohere_client is None:
            logger.warning("Cohere reranker not configured, returning initial results")
            return candidates[:RERANK_TOP_K]
        
        try:
            # Prepare texts for reranking
            texts = [c.get("text", "") for c in candidates]
            
            # Cohere rerank
            rerank_results = self.cohere_client.rerank(
                query=query,
                documents=texts,
                top_n=RERANK_TOP_K,
                model=RERANK_MODEL
            )
            
            # Map rerank results back to candidates
            reranked = []
            for result in rerank_results.results:
                idx = result.index
                candidate = candidates[idx]
                candidate["rerank_score"] = result.relevance_score
                if result.relevance_score >= RERANK_THRESHOLD:
                    reranked.append(candidate)
            
            logger.info(f"Reranked {len(reranked)} results (threshold: {RERANK_THRESHOLD})")
            return reranked
        
        except Exception as e:
            logger.error(f"Reranking failed: {str(e)}, returning top candidates")
            return candidates[:RERANK_TOP_K]
    
    def assemble_context(self, reranked_results: List[Dict], max_tokens: int = 3000) -> Dict:
        """Assemble final context with token budget constraint"""
        context_chunks = []
        token_count = 0
        citations = {}
        
        for result in reranked_results:
            text = result.get("text", "")
            metadata = result.get("metadata", {})
            score = result.get("rerank_score", result.get("similarity_score", 0))
            
            # Approximate token count (4 chars per token)
            estimated_tokens = len(text) / 4
            
            if token_count + estimated_tokens <= max_tokens:
                context_chunks.append({
                    "text": text,
                    "metadata": metadata,
                    "relevance_score": score
                })
                
                # Track citation
                doc = metadata.get("source", "Unknown")
                page = metadata.get("page", "N/A")
                if doc not in citations:
                    citations[doc] = []
                citations[doc].append(page)
                
                token_count += estimated_tokens
            else:
                logger.info(f"Stopping context assembly at {token_count:.0f} tokens")
                break
        
        return {
            "context_chunks": context_chunks,
            "total_chunks": len(context_chunks),
            "estimated_tokens": int(token_count),
            "citations": citations
        }
    
    def execute_retrieve_rerank(self, query: str) -> Dict:
        """Execute complete Retrieve & Rerank pipeline"""
        logger.info(f"Executing Retrieve & Rerank for: {query}")
        
        # Phase 1: Initial retrieval
        candidates = self.retrieve_initial(query, top_k=RETRIEVAL_TOP_K)
        if not candidates:
            return {"status": "error", "message": "No candidates retrieved"}
        
        logger.info(f"Phase 1 complete: {len(candidates)} candidates retrieved")
        
        # Phase 2: Reranking
        reranked = self.rerank_results(query, candidates)
        if not reranked:
            logger.warning("Reranking returned no results, using top candidates")
            reranked = candidates[:RERANK_TOP_K]
        
        logger.info(f"Phase 2 complete: {len(reranked)} results reranked")
        
        # Phase 3: Context assembly
        final_context = self.assemble_context(reranked)
        
        return {
            "status": "success",
            "query": query,
            "retrieval_phase": {
                "candidates_retrieved": len(candidates),
                "top_scores": [round(c.get("similarity_score", 0), 4) for c in candidates[:3]]
            },
            "reranking_phase": {
                "results_after_rerank": len(reranked),
                "rerank_scores": [round(r.get("rerank_score", 0), 4) for r in reranked[:3]]
            },
            "context": final_context
        }
