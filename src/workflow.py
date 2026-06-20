"""
Main vulnerability assessment workflow (Core: NOT a chatbot, process-driven)
"""
import logging
import json
import uuid
import re
from datetime import datetime
from typing import Dict, Optional
from src.vector_store import VectorStore
from src.retrieval import RetrievalPipeline
from src.llm_integration import LLMIntegration
from src.security import SecurityGuardrails
from src.prompting import PromptingFramework
from config.settings import COHERE_API_KEY, MAX_CONTEXT_TOKENS, MAX_OUTPUT_TOKENS

logger = logging.getLogger(__name__)


class VulnerabilityAssessmentWorkflow:
    """
    Automated vulnerability assessment workflow (NOT a chatbot).
    
    Process:
    1. Input validation (security guardrails)
    2. Component identification
    3. Retrieve relevant security documentation (Retrieve & Rerank)
    4. Generate structured assessment using LLM with CoT reasoning
    5. Validate output (hallucination checking)
    6. Return structured report with citations
    """
    
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store
        self.retrieval_pipeline = RetrievalPipeline(vector_store, COHERE_API_KEY)
        self.llm = LLMIntegration()
        self.security = SecurityGuardrails()
        self.assessment_history = []
    
    def assess_vulnerability(self, user_input: str, metadata: Optional[Dict] = None) -> Dict:
        """Execute complete vulnerability assessment workflow"""
        
        assessment_id = str(uuid.uuid4())[:8]
        logger.info(f"Starting assessment {assessment_id}")
        
        result = {
            "assessment_id": assessment_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "pending",
            "stages": {}
        }
        
        # ===== STAGE 1: Input Validation =====
        logger.info("Stage 1: Input Validation")
        is_valid, error_msg = self.security.validate_input(user_input)
        result["stages"]["input_validation"] = {
            "status": "passed" if is_valid else "failed",
            "error": error_msg
        }
        
        if not is_valid:
            result["status"] = "rejected"
            result["error"] = error_msg
            logger.warning(f"Assessment rejected: {error_msg}")
            return result
        
        # ===== STAGE 2: Component Identification =====
        logger.info("Stage 2: Component Identification")
        components = PromptingFramework._identify_components(user_input)
        result["stages"]["component_identification"] = {"components": components}
        
        # ===== STAGE 3: Retrieve & Rerank =====
        logger.info("Stage 3: Retrieval Pipeline")
        try:
            retrieval_result = self.retrieval_pipeline.execute_retrieve_rerank(user_input)
            result["stages"]["retrieval"] = {
                "status": retrieval_result.get("status"),
                "candidates_retrieved": retrieval_result.get("retrieval_phase", {}).get("candidates_retrieved"),
                "final_results": retrieval_result.get("reranking_phase", {}).get("results_after_rerank"),
                "context_tokens": retrieval_result.get("context", {}).get("estimated_tokens")
            }
            retrieved_context = retrieval_result
            if retrieval_result.get("status") != "success":
                assessment_output = self._build_fallback_assessment(
                    user_input,
                    {"context": {"context_chunks": [], "citations": {}}},
                    {"response": retrieval_result.get("message", "No candidates retrieved"), "provider": "none", "fallback": True}
                )
                result["status"] = "completed"
                result["assessment"] = assessment_output
                result["metadata"] = metadata or {}
                result["warning"] = retrieval_result.get("message", "Retrieval did not return context.")
                self.assessment_history.append(result)
                return result
        except Exception as e:
            logger.error(f"Retrieval failed: {str(e)}")
            result["stages"]["retrieval"] = {"status": "failed", "error": str(e)}
            assessment_output = self._build_fallback_assessment(
                user_input,
                {"context": {"context_chunks": [], "citations": {}}},
                {"response": str(e), "provider": "none", "fallback": True}
            )
            result["status"] = "completed"
            result["assessment"] = assessment_output
            result["metadata"] = metadata or {}
            result["warning"] = "Retrieval failed; generated fallback assessment."
            self.assessment_history.append(result)
            return result
        
        # ===== STAGE 4: LLM Assessment with CoT =====
        logger.info("Stage 4: LLM Assessment with Chain-of-Thought")
        try:
            # Build CoT prompt
            cot_prompt = PromptingFramework.build_cot_prompt(
                user_input,
                retrieved_context.get("context", {}).get("context_chunks", [])
            )
            
            # Call LLM
            llm_result = self.llm.generate_assessment(user_input, retrieved_context)
            result["stages"]["llm_generation"] = {
                "status": llm_result.get("status"),
                "provider": llm_result.get("provider"),
                "fallback_mode": llm_result.get("fallback")
            }
            
            llm_response = llm_result.get("response", "")
            
            if llm_result.get("fallback"):
                logger.info("Fallback mode active - building structured context-based assessment")
                assessment_output = self._build_fallback_assessment(user_input, retrieved_context, llm_result)
                result["status"] = "completed"
                result["assessment"] = assessment_output
                result["metadata"] = metadata or {}
                self.assessment_history.append(result)
                logger.info(f"Assessment {assessment_id} completed (fallback mode)")
                return result
        except Exception as e:
            logger.error(f"LLM generation failed: {str(e)}")
            result["stages"]["llm_generation"] = {"status": "failed", "error": str(e)}
            return result
        
        # ===== STAGE 5: Output Validation =====
        logger.info("Stage 5: Output Validation (Hallucination Check)")
        is_output_valid, validation_info = self.security.validate_output(llm_response, retrieved_context)
        result["stages"]["output_validation"] = validation_info
        
        if not is_output_valid:
            logger.warning(f"Output validation failed: {validation_info}")
            if validation_info.get("status") == "hallucination_detected":
                result["warning"] = "Response contained unsupported claims and was filtered."
        
        # ===== STAGE 6: Sanitization & Formatting =====
        logger.info("Stage 6: Output Sanitization")
        sanitized_response = self.security.sanitize_output(llm_response)
        
        # Parse final output
        try:
            assessment_output = self._parse_assessment_json(sanitized_response)
        except json.JSONDecodeError:
            logger.error("Could not parse LLM output as JSON")
            assessment_output = self._build_fallback_assessment(
                user_input,
                retrieved_context,
                {"response": sanitized_response, "provider": llm_result.get("provider"), "fallback": False}
            )
        
        # ===== FINAL RESULT =====
        result["status"] = "completed"
        result["assessment"] = assessment_output
        result["metadata"] = metadata or {}
        
        # Store in history
        self.assessment_history.append(result)
        logger.info(f"Assessment {assessment_id} completed successfully")
        
        return result

    @staticmethod
    def _parse_assessment_json(response: str) -> Dict:
        """Parse model JSON, including common fenced-code responses."""
        cleaned = response.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(cleaned[start:end + 1])
            raise

    @staticmethod
    def _build_fallback_assessment(user_input: str, retrieved_context: Dict, llm_result: Dict) -> Dict:
        """Return a consistent assessment shape when the LLM/API output is unavailable."""
        context = retrieved_context.get("context", {})
        chunks = context.get("context_chunks", [])
        citations = []
        retrieved_chunks = []
        for chunk in chunks[:5]:
            metadata = chunk.get("metadata", {})
            raw_text = chunk.get("text", "")
            citations.append({
                "document": metadata.get("source", "Unknown"),
                "page": metadata.get("page", "N/A"),
                "excerpt": " ".join(raw_text.split())[:280]
            })
            retrieved_chunks.append({
                "rank": len(retrieved_chunks) + 1,
                "document": metadata.get("source", "Unknown"),
                "page": metadata.get("page", "N/A"),
                "chunk": metadata.get("chunk", "N/A"),
                "relevance_score": chunk.get("relevance_score", 0),
                "text": raw_text
            })

        severity = "INFO"
        cvss = 0.0
        lowered = user_input.lower()
        if any(term in lowered for term in ["critical", "cvss: 9", "cvss 9", "root", "remote code execution", "rce"]):
            severity, cvss = "CRITICAL", 9.0
        elif any(term in lowered for term in ["high", "cvss: 7", "cvss 7", "exploit", "unauthenticated"]):
            severity, cvss = "HIGH", 7.5
        elif any(term in lowered for term in ["medium", "cvss: 4", "cvss 4", "weak", "outdated"]):
            severity, cvss = "MEDIUM", 5.0
        elif any(term in lowered for term in ["low", "informational"]):
            severity, cvss = "LOW", 2.0

        sources = [f"{c['document']}, page {c['page']}" for c in citations]
        return {
            "severity": severity,
            "cvss_score": cvss,
            "summary": (
                "AI generation is unavailable or returned unstructured output. "
                "The system retrieved relevant security documentation and prepared a manual-review assessment."
            ),
            "vulnerabilities": [
                {
                    "id": "fallback_1",
                    "name": "Manual review required for uploaded scan findings",
                    "description": (
                        "Review the submitted scanner output against the retrieved knowledge-base excerpts. "
                        "Prioritize exposed services, outdated software, weak authentication, and findings already marked high or critical by the scanner."
                    ),
                    "affected_components": PromptingFramework._identify_components(user_input).get("architecture", []) or ["Uploaded report"],
                    "severity": severity,
                    "cvss_score": cvss,
                    "remediation_steps": [
                        {
                            "step": 1,
                            "action": "Validate each scanner finding and remove false positives.",
                            "citation": sources[0] if sources else "Retrieved context unavailable"
                        },
                        {
                            "step": 2,
                            "action": "Patch affected software, close unnecessary ports, and harden exposed services.",
                            "citation": sources[1] if len(sources) > 1 else (sources[0] if sources else "Retrieved context unavailable")
                        },
                        {
                            "step": 3,
                            "action": "Retest with Nmap, Nessus, or OpenVAS and compare results after remediation.",
                            "citation": sources[2] if len(sources) > 2 else (sources[0] if sources else "Retrieved context unavailable")
                        }
                    ]
                }
            ],
            "compliance_gaps": [],
            "recommendations": [
                {
                    "priority": severity,
                    "action": "Use the retrieved citations below to complete analyst validation before production sign-off.",
                    "expected_impact": "Reduces unsupported AI claims while preserving an actionable assessment workflow."
                }
            ],
            "citations": citations,
            "retrieved_chunks": retrieved_chunks,
            "fallback_warning": (
                "AI generation is offline or failed. Displaying a partial RAG response with "
                "the exact retrieved knowledge-base chunks and page citations for manual review."
            ),
            "ai_confidence": 0.35,
            "fallback_mode": True,
            "provider": llm_result.get("provider", "none"),
            "raw_response": llm_result.get("response", "")[:3000]
        }
    
    def batch_assess(self, submissions: list) -> Dict:
        """Assess multiple submissions (batch processing mode)"""
        logger.info(f"Starting batch assessment of {len(submissions)} items")
        
        batch_id = str(uuid.uuid4())[:8]
        results = {
            "batch_id": batch_id,
            "timestamp": datetime.utcnow().isoformat(),
            "total_submissions": len(submissions),
            "assessments": [],
            "summary": {
                "critical": 0,
                "high": 0,
                "medium": 0,
                "low": 0
            }
        }
        
        for i, submission in enumerate(submissions, 1):
            logger.info(f"Processing batch item {i}/{len(submissions)}")
            assessment = self.assess_vulnerability(
                submission.get("input", ""),
                metadata={"batch_index": i}
            )
            results["assessments"].append(assessment)
            
            # Update summary
            if assessment.get("status") == "completed":
                vulns = assessment.get("assessment", {}).get("vulnerabilities", [])
                for vuln in vulns:
                    severity = vuln.get("severity", "").lower()
                    if severity in results["summary"]:
                        results["summary"][severity] += 1
        
        logger.info(f"Batch {batch_id} completed: {len(results['assessments'])} assessments")
        return results
    
    def get_assessment_history(self, limit: int = 10) -> list:
        """Retrieve assessment history"""
        return self.assessment_history[-limit:]
    
    def update_document(self, doc_id: str, new_content: str, page_num: int) -> Dict:
        """Dynamic document update (CRUD Update)"""
        logger.info(f"Updating document {doc_id} page {page_num}")

        delete_result = self.vector_store.delete_by_metadata({
            "$and": [{"doc_id": doc_id}, {"page": page_num}]
        })
        update_result = self.vector_store.upsert_documents([{
            "id": f"{doc_id}_p{page_num}",
            "text": new_content,
            "metadata": {
                "source": doc_id,
                "page": page_num,
                "doc_id": doc_id,
                "updated": True
            }
        }])

        update_result["previous_chunks_deleted"] = delete_result.get("documents_deleted", 0)
        return update_result
    
    def delete_document(self, doc_id: str, page_num: Optional[int] = None) -> Dict:
        """Delete all chunks for a document or one page using metadata filters."""
        if page_num is None:
            logger.info(f"Deleting document {doc_id}")
            return self.vector_store.delete_by_metadata({"doc_id": doc_id})

        logger.info(f"Deleting document {doc_id} page {page_num}")
        return self.vector_store.delete_by_metadata({
            "$and": [{"doc_id": doc_id}, {"page": page_num}]
        })
    
    def get_system_stats(self) -> Dict:
        """Get system statistics"""
        vector_stats = self.vector_store.get_collection_stats()
        
        return {
            "vector_store": vector_stats,
            "total_assessments": len(self.assessment_history),
            "recent_assessments": len([a for a in self.assessment_history if a.get("status") == "completed"]),
            "llm_provider_status": {
                "openai": "initialized" if self.llm.openai_client else "not_initialized",
                "anthropic": "initialized" if self.llm.anthropic_client else "not_initialized"
            }
        }
