"""
Flask API application for RAG Vulnerability Assessment System
"""

import logging
import os
import json
from flask import Flask, request, jsonify, render_template, send_file
from flask_cors import CORS
from datetime import datetime
from werkzeug.utils import secure_filename

from src.report_parser import extract_report_text
from src.report_generator import build_assessment_pdf
from config.settings import (
    PDF_DATA_DIR,
    VECTOR_DB_PATH,
    EMBEDDING_MODEL,
    APP_PORT,
    DEBUG_MODE,
    LOG_LEVEL,
)

# Setup logging
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Global components (initialized lazily)
vector_store = None
workflow = None
doc_processor = None
_initialized = False
assessment_reports = {}

def initialize_system():
    """Initialize vector store, document processor and workflow components."""
    global vector_store, workflow, doc_processor, _initialized
    if _initialized:
        return
    logger.info("Initializing RAG system...")
    from src.document_processor import DocumentProcessor
    from src.vector_store import VectorStore
    from src.workflow import VulnerabilityAssessmentWorkflow

    # Vector store
    logger.info(f"Initializing vector store at {VECTOR_DB_PATH}...")
    auto_index = os.getenv("AUTO_INDEX_ON_STARTUP", "false").lower() == "true"
    vector_store = VectorStore(
        db_path=VECTOR_DB_PATH,
        embedding_model=EMBEDDING_MODEL,
        reset_on_schema_error=auto_index,
    )

    # Populate if empty
    stats = vector_store.get_collection_stats()
    if stats.get("total_documents", 0) == 0 and auto_index:
        logger.info("Vector store empty - processing PDFs...")
        doc_processor = DocumentProcessor(PDF_DATA_DIR)
        chunks, process_stats = doc_processor.process_all_pdfs()
        if chunks:
            batch = doc_processor.create_batch_insert(chunks)
            logger.info(f"Inserting {len(batch)} chunks into vector store...")
            vector_store.add_documents(batch)
            logger.info(f"Vector store initialized: {process_stats}")
        else:
            logger.warning("No PDFs found or processed")
    elif stats.get("total_documents", 0) == 0:
        logger.warning(
            "Vector store is empty. Run initialize_system.py, upload PDFs from Manage Docs, "
            "or set AUTO_INDEX_ON_STARTUP=true to index bundled PDFs during startup."
        )
    else:
        logger.info(f"Vector store already populated: {stats.get('total_documents')} documents")

    # Workflow
    logger.info("Initializing vulnerability assessment workflow...")
    workflow = VulnerabilityAssessmentWorkflow(vector_store)
    logger.info("RAG system initialization complete!")
    _initialized = True

@app.before_request
def ensure_system_initialized():
    """Lazy initialization keeps imports and dev-server startup responsive."""
    if request.path.startswith("/api") or request.path == "/health":
        initialize_system()

@app.route("/", methods=["GET"])
def index():
    """Root endpoint returning the web UI"""
    return render_template("index.html")

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    try:
        stats = workflow.get_system_stats()
        return jsonify({
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "stats": stats
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500

@app.route("/api/assess", methods=["POST"])
def assess_vulnerability():
    """Submit text or uploaded scanner report for vulnerability assessment."""
    try:
        metadata = {}
        if request.content_type and request.content_type.startswith("multipart/form-data"):
            uploaded = request.files.get("report")
            text_input = request.form.get("input", "").strip()
            if uploaded and uploaded.filename:
                filename = secure_filename(uploaded.filename)
                parsed = extract_report_text(uploaded.stream, filename)
                user_input = parsed["text"]
                metadata.update({
                    "filename": parsed["filename"],
                    "report_type": parsed["report_type"],
                    "truncated": parsed["truncated"],
                    "finding_count": parsed.get("finding_count", 0),
                    "normalized_findings": parsed.get("normalized_findings", [])[:20],
                })
                if text_input:
                    user_input = f"{text_input}\n\nUPLOADED {parsed['report_type']} REPORT ({filename}):\n{user_input}"
            else:
                user_input = text_input
            metadata.update(json.loads(request.form.get("metadata", "{}") or "{}"))
        else:
            data = request.get_json(silent=True) or {}
            user_input = data.get("input", "")
            metadata = data.get("metadata", {})

        if not user_input or not str(user_input).strip():
            return jsonify({"error": "Missing assessment input or uploaded report"}), 400

        user_input = str(user_input).strip()
        logger.info(f"Assessment request: {user_input[:100]}...")
        result = workflow.assess_vulnerability(user_input, metadata)
        if result.get("status") == "completed":
            assessment_reports[result["assessment_id"]] = result
        return jsonify(result), 200 if result.get("status") == "completed" else 400
    except Exception as e:
        logger.error(f"Assessment error: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/report/<assessment_id>/pdf", methods=["GET"])
def download_assessment_pdf(assessment_id):
    """Download a completed assessment as a PDF report."""
    result = assessment_reports.get(assessment_id)
    if not result:
        for item in workflow.get_assessment_history(limit=100):
            if item.get("assessment_id") == assessment_id:
                result = item
                break
    if not result:
        return jsonify({"error": "Assessment not found"}), 404

    pdf_stream = build_assessment_pdf(result)
    return send_file(
        pdf_stream,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"security-assessment-{assessment_id}.pdf",
    )

@app.route("/api/batch-assess", methods=["POST"])
def batch_assess():
    """Submit multiple items for batch assessment"""
    try:
        data = request.get_json()
        if not data or "submissions" not in data:
            return jsonify({"error": "Missing 'submissions' field"}), 400
        submissions = data.get("submissions")
        if not isinstance(submissions, list) or len(submissions) == 0:
            return jsonify({"error": "submissions must be a non-empty list"}), 400
        logger.info(f"Batch assessment request: {len(submissions)} items")
        result = workflow.batch_assess(submissions)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Batch assessment error: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/documents", methods=["GET"])
def list_documents():
    """List all indexed documents in vector store"""
    try:
        stats = vector_store.get_collection_stats()
        indexed = vector_store.list_documents()
        documents = []
        for doc in indexed.get("documents", []):
            documents.append({
                "doc_id": doc.get("doc_id"),
                "source": doc.get("source"),
                "page_count": doc.get("page_count"),
                "chunks": doc.get("chunks"),
            })
        return jsonify({"status": "success", "stats": stats, "documents": documents}), 200
    except Exception as e:
        logger.error(f"Error listing documents: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/documents", methods=["POST"])
def upload_document():
    """Upload and index a new PDF knowledge-base document."""
    try:
        uploaded = request.files.get("document")
        if not uploaded or not uploaded.filename:
            return jsonify({"error": "Missing PDF document"}), 400
        filename = secure_filename(uploaded.filename)
        if not filename.lower().endswith(".pdf"):
            return jsonify({"error": "Only PDF knowledge-base documents are supported"}), 400

        os.makedirs(PDF_DATA_DIR, exist_ok=True)
        target_path = os.path.join(PDF_DATA_DIR, filename)
        uploaded.save(target_path)

        from src.document_processor import DocumentProcessor
        processor = DocumentProcessor(PDF_DATA_DIR)
        chunks = processor.process_pdf(target_path)
        batch = processor.create_batch_insert(chunks)
        index_result = vector_store.upsert_documents(batch)
        return jsonify({
            "status": "success",
            "filename": filename,
            "chunks_indexed": len(batch),
            "documents_upserted": index_result.get("documents_upserted", 0),
        }), 200
    except Exception as e:
        logger.error(f"Error uploading document: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/documents/<doc_id>", methods=["PUT"])
def update_document(doc_id):
    """Update a document (Dynamic CRUD Update)"""
    try:
        data = request.get_json()
        if not data or "content" not in data or "page" not in data:
            return jsonify({"error": "Missing 'content' or 'page' field"}), 400
        result = workflow.update_document(doc_id, data.get("content"), data.get("page"))
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error updating document: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/documents/<doc_id>", methods=["DELETE"])
def delete_document(doc_id):
    """Delete a document (Dynamic CRUD Delete)"""
    try:
        result = workflow.delete_document(doc_id)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error deleting document: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/documents/<doc_id>/pages/<int:page_num>", methods=["DELETE"])
def delete_document_page(doc_id, page_num):
    """Delete one indexed page from a document without rebuilding the index."""
    try:
        result = workflow.delete_document(doc_id, page_num=page_num)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error deleting document page: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/history", methods=["GET"])
def get_assessment_history():
    """Get assessment history"""
    try:
        limit = request.args.get("limit", 10, type=int)
        history = workflow.get_assessment_history(limit)
        return jsonify({"status": "success", "assessments": history, "count": len(history)}), 200
    except Exception as e:
        logger.error(f"Error retrieving history: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/search", methods=["POST"])
def search_docs():
    """Search vector database directly"""
    try:
        data = request.get_json()
        if not data or "query" not in data:
            return jsonify({"error": "Missing 'query' field"}), 400
        query = data.get("query")
        top_k = data.get("top_k", 10)
        result = vector_store.search(query, top_k=top_k)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Search error: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get system statistics"""
    try:
        stats = workflow.get_system_stats()
        return jsonify({"status": "success", "stats": stats}), 200
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    try:
        logger.info(f"Starting Flask server on port {APP_PORT}...")
        app.run(host="0.0.0.0", port=APP_PORT, debug=DEBUG_MODE)
    except Exception as e:
        logger.critical(f"Failed to start application: {str(e)}")
        raise
