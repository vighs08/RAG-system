"""
Vector store management with CRUD operations for dynamic document management
"""
import os
import shutil
from datetime import datetime
import chromadb
from chromadb.config import Settings
from typing import List, Dict
from sentence_transformers import SentenceTransformer
import logging



logger = logging.getLogger(__name__)


class VectorStoreSchemaError(RuntimeError):
    """Raised when an existing Chroma DB cannot be opened by the installed Chroma version."""


class VectorStore:
    """Chroma-based vector store with CRUD operations"""
    
    def __init__(
        self,
        db_path: str = "./data/vector_db",
        embedding_model: str = "all-MiniLM-L6-v2",
        reset_on_schema_error: bool = False,
    ):
        self.db_path = db_path
        self.embedding_model_name = embedding_model
        
        # Initialize embeddings
        self.embedding_model = SentenceTransformer(embedding_model)
        
        os.makedirs(db_path, exist_ok=True)

        try:
            self._connect(db_path)
        except Exception as e:
            if reset_on_schema_error and self._is_schema_error(e):
                backup_path = self._backup_incompatible_db(db_path)
                logger.warning(
                    "Incompatible Chroma DB schema detected. Backed up old DB to %s and creating a fresh index.",
                    backup_path,
                )
                os.makedirs(db_path, exist_ok=True)
                self._connect(db_path)
            elif self._is_schema_error(e):
                raise VectorStoreSchemaError(
                    "Existing Chroma vector DB has an incompatible schema. "
                    "Run initialize_system.py to back it up and rebuild the index."
                ) from e
            else:
                raise
        
        logger.info(f"Vector store initialized at {db_path}")

    def _connect(self, db_path: str):
        """Open Chroma and create/get the collection."""
        self.client = chromadb.PersistentClient(
            path=db_path,
            settings=Settings(anonymized_telemetry=False, allow_reset=True)
        )
        self.collection = self.client.get_or_create_collection(
            name="vulnerability_docs",
            metadata={"hnsw:space": "cosine"}
        )

    @staticmethod
    def _is_schema_error(error: Exception) -> bool:
        message = str(error).lower()
        return "no such column" in message or "collections.topic" in message or "schema" in message

    @staticmethod
    def _backup_incompatible_db(db_path: str) -> str:
        """Move incompatible DB aside instead of deleting user data."""
        if not os.path.exists(db_path):
            return db_path
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        backup_path = f"{db_path}_backup_{timestamp}"
        shutil.move(db_path, backup_path)
        return backup_path
    
    def _embed_texts(self, texts: List[str], batch_size: int = 64) -> List[List[float]]:
        """Embed texts using the SentenceTransformer instance (bypass Chroma ONNX embedding)."""
        embeddings: List[List[float]] = []
        for i in range(0, len(texts), batch_size):
            chunk = texts[i : i + batch_size]
            emb = self.embedding_model.encode(
                chunk,
                batch_size=len(chunk),
                show_progress_bar=False,
                normalize_embeddings=False,
            )
            # Ensure plain python lists (not numpy arrays) for JSON/pickling safety.
            if hasattr(emb, "tolist"):
                emb = emb.tolist()
            embeddings.extend(emb)
        return embeddings

    def add_documents(self, documents: List[Dict]) -> Dict:
        """Add multiple documents to vector store (CRUD Create). Uses internal batching to respect Chroma limits."""
        if not documents:
            return {"status": "error", "message": "No documents to add"}

        # Chroma can reject very large batches. Split into smaller batches.
        # Your error showed max batch size ~5461, so keep a conservative limit.
        batch_size = 2000
        all_ids: List[str] = []

        try:
            for i in range(0, len(documents), batch_size):
                batch_docs = documents[i : i + batch_size]

                ids: List[str] = []
                texts: List[str] = []
                metadata_list: List[Dict] = []

                for doc in batch_docs:
                    ids.append(doc["id"])
                    texts.append(doc["text"])
                    metadata_list.append(doc["metadata"])

                embeddings = self._embed_texts(texts)
                self.collection.add(
                    ids=ids,
                    embeddings=embeddings,
                    documents=texts,
                    metadatas=metadata_list,
                )

                all_ids.extend(ids)
                logger.info(f"Added batch {i // batch_size + 1}: {len(batch_docs)} documents")

            logger.info(f"Added {len(documents)} documents to vector store")
            return {
                "status": "success",
                "documents_added": len(documents),
                "ids": all_ids,
            }
        except Exception as e:
            logger.error(f"Error adding documents: {str(e)}")
            return {"status": "error", "message": str(e)}



    
    def upsert_documents(self, documents: List[Dict]) -> Dict:
        """Update or insert documents (CRUD Update)"""
        if not documents:
            return {"status": "error", "message": "No documents to upsert"}

        batch_size = 2000
        all_ids: List[str] = []
        try:
            for i in range(0, len(documents), batch_size):
                batch_docs = documents[i : i + batch_size]
                ids = []
                texts = []
                metadata_list = []

                for doc in batch_docs:
                    ids.append(doc["id"])
                    texts.append(doc["text"])
                    metadata_list.append(doc["metadata"])

                embeddings = self._embed_texts(texts)
                self.collection.upsert(
                    ids=ids,
                    embeddings=embeddings,
                    documents=texts,
                    metadatas=metadata_list,
                )
                all_ids.extend(ids)
            logger.info(f"Upserted {len(documents)} documents in vector store")
            return {
                "status": "success",
                "documents_upserted": len(documents),
                "ids": all_ids,
            }
        except Exception as e:
            logger.error(f"Error upserting documents: {str(e)}")
            return {"status": "error", "message": str(e)}

    
    def delete_documents(self, doc_ids: List[str]) -> Dict:
        """Delete documents by ID (CRUD Delete)"""
        if not doc_ids:
            return {"status": "error", "message": "No document IDs to delete"}
        
        try:
            self.collection.delete(ids=doc_ids)
            logger.info(f"Deleted {len(doc_ids)} documents from vector store")
            return {
                "status": "success",
                "documents_deleted": len(doc_ids)
            }
        except Exception as e:
            logger.error(f"Error deleting documents: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    def search(self, query: str, top_k: int = 15) -> Dict:
        """Search vector store for similar documents"""
        try:
            query_embedding = self._embed_texts([query])[0]
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances"]
            )
            
            if not results or not results["documents"] or not results["documents"][0]:
                return {
                    "status": "success",
                    "results": [],
                    "query": query
                }
            
            # Format results
            formatted_results = []
            for i, (doc, metadata, distance) in enumerate(zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0]
            )):
                # Convert distance to similarity score (cosine: distance is 1-similarity)
                similarity = 1 - distance
                formatted_results.append({
                    "rank": i + 1,
                    "text": doc,
                    "metadata": metadata,
                    "similarity_score": round(similarity, 4),
                    "distance": round(distance, 4)
                })
            
            logger.info(f"Search query '{query}' returned {len(formatted_results)} results")
            return {
                "status": "success",
                "results": formatted_results,
                "query": query,
                "count": len(formatted_results)
            }
        except Exception as e:
            logger.error(f"Error searching vector store: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    def get_collection_stats(self) -> Dict:
        """Get statistics about the vector store"""
        try:
            count = self.collection.count()
            docs = self.list_documents()
            compact_sources = []
            if docs.get("status") == "success":
                for doc in docs.get("documents", [])[:25]:
                    compact_sources.append({
                        "doc_id": doc.get("doc_id"),
                        "source": doc.get("source"),
                        "page_count": doc.get("page_count"),
                        "chunks": doc.get("chunks"),
                    })
            return {
                "total_documents": count,
                "collection_name": "vulnerability_docs",
                "embedding_model": self.embedding_model_name,
                "indexed_sources": docs.get("count", 0) if docs.get("status") == "success" else 0,
                "sources": compact_sources
            }
        except Exception as e:
            logger.error(f"Error getting stats: {str(e)}")
            return {"status": "error", "message": str(e)}

    def list_documents(self) -> Dict:
        """List indexed sources grouped by document ID and page metadata."""
        try:
            data = self.collection.get(include=["metadatas"])
            grouped = {}
            for metadata in data.get("metadatas", []) or []:
                if not metadata:
                    continue
                doc_id = metadata.get("doc_id") or metadata.get("source") or "Unknown"
                source = metadata.get("source", doc_id)
                page = metadata.get("page")
                if doc_id not in grouped:
                    grouped[doc_id] = {"doc_id": doc_id, "source": source, "pages": set(), "chunks": 0}
                grouped[doc_id]["chunks"] += 1
                if page is not None:
                    grouped[doc_id]["pages"].add(page)

            documents = []
            for item in grouped.values():
                pages = sorted(item["pages"], key=lambda p: str(p))
                documents.append({
                    "doc_id": item["doc_id"],
                    "source": item["source"],
                    "pages": pages,
                    "page_count": len(pages),
                    "chunks": item["chunks"],
                })
            documents.sort(key=lambda item: item["source"].lower())
            return {"status": "success", "count": len(documents), "documents": documents}
        except Exception as e:
            logger.error(f"Error listing indexed documents: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    def delete_by_metadata(self, metadata_filter: Dict) -> Dict:
        """Delete documents matching metadata criteria"""
        try:
            before = self.collection.count()
            self.collection.delete(where=metadata_filter)
            after = self.collection.count()
            deleted = max(before - after, 0)
            logger.info(f"Deleted documents matching filter: {metadata_filter}")
            return {"status": "success", "filter": metadata_filter, "documents_deleted": deleted}
        except Exception as e:
            logger.error(f"Error deleting by metadata: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    def persist(self):
        """Persist vector store to disk"""
        try:
            self.client.persist()
            logger.info("Vector store persisted to disk")
        except Exception as e:
            logger.warning(f"Vector store persistence: {str(e)}")
