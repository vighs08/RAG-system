"""
Document processing for PDF ingestion with page-level indexing and metadata
"""
import os
import pdfplumber
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Tuple
from tqdm import tqdm
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class DocumentChunk:
    """Represents a chunk of text from a document"""
    document_id: str
    document_name: str
    page_num: int
    chunk_num: int
    text: str
    metadata: Dict


class DocumentProcessor:
    """Process PDFs and create indexed chunks with metadata"""
    
    def __init__(self, pdf_dir: str, chunk_size: int = 1000, chunk_overlap: int = 100):
        self.pdf_dir = pdf_dir
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.documents = {}
        
    def extract_pdf_content(self, pdf_path: str) -> List[Tuple[int, str]]:
        """Extract text from PDF with page numbers"""
        pages = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text()
                    if text and text.strip():
                        pages.append((page_num, text))
            logger.info(f"Extracted {len(pages)} pages from {pdf_path}")
        except Exception as e:
            logger.error(f"Error extracting {pdf_path}: {str(e)}")
        return pages
    
    def chunk_text(self, text: str, page_num: int) -> List[Dict]:
        """Split text into overlapping chunks"""
        chunks = []
        words = text.split()
        current_chunk = []
        current_size = 0
        chunk_num = 0
        
        for word in words:
            word_size = len(word) + 1
            if current_size + word_size > self.chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunks.append({
                    "chunk_num": chunk_num,
                    "text": chunk_text,
                    "page_num": page_num,
                    "size": len(chunk_text)
                })
                chunk_num += 1
                
                # Keep overlap
                overlap_words = max(0, len(current_chunk) - (self.chunk_overlap // 5))
                current_chunk = current_chunk[overlap_words:]
                current_size = sum(len(w) + 1 for w in current_chunk)
            
            current_chunk.append(word)
            current_size += word_size
        
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append({
                "chunk_num": chunk_num,
                "text": chunk_text,
                "page_num": page_num,
                "size": len(chunk_text)
            })
        
        return chunks
    
    def process_pdf(self, pdf_path: str) -> List[DocumentChunk]:
        """Process single PDF into chunks with metadata"""
        pdf_name = Path(pdf_path).name
        doc_id = pdf_name.replace(".pdf", "")
        
        logger.info(f"Processing {pdf_name}...")
        pages = self.extract_pdf_content(pdf_path)
        
        chunks = []
        for page_num, page_text in pages:
            page_chunks = self.chunk_text(page_text, page_num)
            for chunk_dict in page_chunks:
                doc_chunk = DocumentChunk(
                    document_id=doc_id,
                    document_name=pdf_name,
                    page_num=chunk_dict["page_num"],
                    chunk_num=chunk_dict["chunk_num"],
                    text=chunk_dict["text"],
                    metadata={
                        "source": pdf_name,
                        "page": chunk_dict["page_num"],
                        "chunk": chunk_dict["chunk_num"],
                        "char_length": chunk_dict["size"],
                        "doc_id": doc_id
                    }
                )
                chunks.append(doc_chunk)
        
        logger.info(f"Created {len(chunks)} chunks from {pdf_name}")
        return chunks
    
    def process_all_pdfs(self) -> Tuple[List[DocumentChunk], Dict]:
        """Process all PDFs in directory"""
        all_chunks = []
        stats = {
            "total_pdfs": 0,
            "total_chunks": 0,
            "total_pages": 0,
            "failed_pdfs": []
        }
        
        if not os.path.exists(self.pdf_dir):
            logger.error(f"PDF directory not found: {self.pdf_dir}")
            return all_chunks, stats
        
        pdf_files = list(Path(self.pdf_dir).glob("*.pdf"))
        logger.info(f"Found {len(pdf_files)} PDFs to process")
        
        for pdf_path in tqdm(pdf_files, desc="Processing PDFs"):
            try:
                chunks = self.process_pdf(str(pdf_path))
                all_chunks.extend(chunks)
                stats["total_pdfs"] += 1
                stats["total_chunks"] += len(chunks)
                
                # Count unique pages
                unique_pages = len(set(c.page_num for c in chunks))
                stats["total_pages"] += unique_pages
                
            except Exception as e:
                logger.error(f"Failed to process {pdf_path.name}: {str(e)}")
                stats["failed_pdfs"].append(pdf_path.name)
        
        logger.info(f"Processing complete: {stats['total_pdfs']} PDFs, "
                   f"{stats['total_chunks']} chunks, {stats['total_pages']} pages")
        
        return all_chunks, stats
    
    def create_batch_insert(self, chunks: List[DocumentChunk]) -> List[Dict]:
        """Format chunks for batch insertion into vector DB"""
        batch = []
        for chunk in chunks:
            batch.append({
                "id": f"{chunk.document_id}_p{chunk.page_num}_c{chunk.chunk_num}",
                "text": chunk.text,
                "metadata": chunk.metadata,
                "document_name": chunk.document_name,
                "page_num": chunk.page_num
            })
        return batch
