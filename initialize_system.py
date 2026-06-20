"""
System initialization script - processes PDFs and initializes vector database
Run this ONCE before starting the application
"""
import logging
import sys
import os
from pathlib import Path
from src.document_processor import DocumentProcessor
from src.vector_store import VectorStore
from config.settings import PDF_DATA_DIR, VECTOR_DB_PATH, EMBEDDING_MODEL

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def initialize():
    """Initialize RAG system"""
    
    logger.info("=" * 80)
    logger.info("RAG VULNERABILITY ASSESSMENT SYSTEM - INITIALIZATION")
    logger.info("=" * 80)
    
    # Check PDF directory
    if not os.path.exists(PDF_DATA_DIR):
        logger.error(f"PDF directory not found: {PDF_DATA_DIR}")
        logger.info("Please ensure all PDF files are in data/pdfs/")
        return False
    
    pdf_files = list(Path(PDF_DATA_DIR).glob("*.pdf"))
    logger.info(f"Found {len(pdf_files)} PDF files in {PDF_DATA_DIR}")
    
    if not pdf_files:
        logger.error("No PDFs found! Please place PDF files in data/pdfs/")
        return False
    
    # Initialize vector store
    logger.info(f"\nInitializing vector store at {VECTOR_DB_PATH}...")
    try:
        vector_store = VectorStore(
            db_path=VECTOR_DB_PATH,
            embedding_model=EMBEDDING_MODEL,
            reset_on_schema_error=True,
        )
        logger.info("✓ Vector store initialized")
    except Exception as e:
        logger.error(f"✗ Failed to initialize vector store: {str(e)}")
        return False
    
    # Check if already populated
    stats = vector_store.get_collection_stats()
    if stats.get("total_documents", 0) > 0:
        logger.info(f"\n✓ Vector store already populated with {stats['total_documents']} documents")
        response = input("Reinitialize? (y/n): ").strip().lower()
        if response != 'y':
            logger.info("Skipping reinitialization")
            return True
    
    # Process PDFs
    logger.info("\nProcessing PDFs...")
    try:
        doc_processor = DocumentProcessor(PDF_DATA_DIR)
        chunks, process_stats = doc_processor.process_all_pdfs()
        
        logger.info(f"Processing complete:")
        logger.info(f"  - Total PDFs: {process_stats['total_pdfs']}")
        logger.info(f"  - Total Pages: {process_stats['total_pages']}")
        logger.info(f"  - Total Chunks: {process_stats['total_chunks']}")
        
        if process_stats['failed_pdfs']:
            logger.warning(f"  - Failed PDFs: {', '.join(process_stats['failed_pdfs'])}")
        
        if not chunks:
            logger.error("No chunks created from PDFs")
            return False
        
    except Exception as e:
        logger.error(f"✗ PDF processing failed: {str(e)}")
        return False
    
    # Insert into vector store
    logger.info(f"\nInserting {len(chunks)} chunks into vector store...")
    try:
        batch = doc_processor.create_batch_insert(chunks)
        result = vector_store.add_documents(batch)
        
        if result.get("status") == "success":
            logger.info(f"✓ Successfully inserted {result.get('documents_added')} documents")
        else:
            logger.error(f"✗ Insertion failed: {result.get('message')}")
            return False
    
    except Exception as e:
        logger.error(f"✗ Vector store insertion failed: {str(e)}")
        return False
    
    # Verify
    logger.info("\nVerifying vector store...")
    try:
        stats = vector_store.get_collection_stats()
        logger.info(f"✓ Vector store stats:")
        logger.info(f"  - Total documents: {stats.get('total_documents')}")
        logger.info(f"  - Embedding model: {stats.get('embedding_model')}")
        logger.info(f"  - Collection: {stats.get('collection_name')}")
    except Exception as e:
        logger.error(f"✗ Verification failed: {str(e)}")
        return False
    
    logger.info("\n" + "=" * 80)
    logger.info("✓ SYSTEM INITIALIZATION COMPLETE")
    logger.info("=" * 80)
    logger.info("\nNext steps:")
    logger.info("1. Copy .env.example to .env and add your API keys:")
    logger.info("   - OPENAI_API_KEY")
    logger.info("   - ANTHROPIC_API_KEY (optional, for fallback)")
    logger.info("   - COHERE_API_KEY (for reranking)")
    logger.info("\n2. Start the Flask server:")
    logger.info("   python app.py")
    logger.info("\n3. Test the system:")
    logger.info("   curl -X POST http://localhost:5000/api/assess \\")
    logger.info("     -H 'Content-Type: application/json' \\")
    logger.info("     -d '{\"input\": \"Your code/config to assess\"}'")
    
    return True


if __name__ == "__main__":
    success = initialize()
    sys.exit(0 if success else 1)
