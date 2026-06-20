"""
Security guardrails: Input validation and output verification
"""
import logging
import re
import json
from typing import Dict, Tuple, Optional
from config.settings import INJECTION_PATTERNS, ENABLE_INPUT_VALIDATION, ENABLE_OUTPUT_VALIDATION

logger = logging.getLogger(__name__)


class SecurityGuardrails:
    """Input and output validation for security"""
    
    @staticmethod
    def validate_input(user_input: str) -> Tuple[bool, Optional[str]]:
        """Validate user input for prompt injection, jailbreaks, out-of-scope queries"""
        
        if not ENABLE_INPUT_VALIDATION:
            return True, None
        
        if not user_input or len(user_input) == 0:
            return False, "Input cannot be empty"
        
        report_markers = [
            "normalized scanner findings",
            "raw report:",
            "nmap scan report",
            "<nessusclientdata",
            "<nmaprun",
            "openvas",
            "greenbone",
        ]
        max_length = 60000 if any(marker in user_input.lower() for marker in report_markers) else 10000
        if len(user_input) > max_length:
            return False, f"Input exceeds maximum length ({max_length} chars)"
        
        # Check for prompt injection patterns
        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, user_input, re.IGNORECASE):
                logger.warning(f"Potential prompt injection detected: {pattern}")
                return False, "Input contains prohibited patterns (prompt injection attempt)"
        
        # Check for out-of-scope queries (not vulnerability-related)
        out_of_scope_keywords = ["math", "poem", "poetry", "cooking", "sports", "joke", "write a story"]
        if any(keyword in user_input.lower() for keyword in out_of_scope_keywords):
            logger.warning(f"Out-of-scope query detected: {user_input[:100]}")
            return False, "Query is out of scope. This system assesses vulnerabilities and security only."
        
        logger.info("Input validation passed")
        return True, None
    
    @staticmethod
    def validate_output(llm_response: str, retrieved_context: Dict) -> Tuple[bool, Dict]:
        """Validate LLM output for hallucinations and contradictions"""
        
        if not ENABLE_OUTPUT_VALIDATION:
            return True, {"status": "validation_disabled"}
        
        try:
            response_json = SecurityGuardrails._parse_json_response(llm_response)
            if response_json is None:
                logger.warning("LLM response is not valid JSON")
                return False, {"status": "invalid_json", "reason": "Response is not JSON"}
            
            # Extract claims from response
            claims = []
            if isinstance(response_json, dict):
                if "vulnerabilities" in response_json:
                    for vuln in response_json.get("vulnerabilities", []):
                        claims.append(vuln.get("description", ""))
                        claims.extend(step.get("action", "") for step in vuln.get("remediation_steps", []) if isinstance(step, dict))
                if "summary" in response_json:
                    claims.append(response_json.get("summary", ""))
                for recommendation in response_json.get("recommendations", []):
                    if isinstance(recommendation, dict):
                        claims.append(recommendation.get("action", ""))
                    else:
                        claims.append(str(recommendation))
            
            # Check if claims are supported by context
            context_text = SecurityGuardrails._extract_context_text(retrieved_context)
            citation_docs = SecurityGuardrails._extract_citation_sources(retrieved_context)
            output_citations = response_json.get("citations", []) if isinstance(response_json, dict) else []

            if claims and not context_text.strip():
                return False, {
                    "status": "hallucination_detected",
                    "reason": "Response contains claims but no retrieved context was available"
                }
            
            unsupported = []
            for claim in claims:
                if claim and not SecurityGuardrails._is_claim_supported(claim, context_text):
                    unsupported.append(claim)

            bad_citations = []
            for citation in output_citations:
                if isinstance(citation, dict):
                    doc = str(citation.get("document", "")).lower()
                    if citation_docs and doc and doc not in citation_docs:
                        bad_citations.append(citation)
            
            if unsupported or bad_citations:
                logger.warning(f"Found {len(unsupported)} unsupported claims")
                return False, {
                    "status": "hallucination_detected",
                    "unsupported_claims": unsupported[:3],  # Report first 3
                    "unsupported_citations": bad_citations[:3],
                    "reason": "Claims not supported by retrieved documentation"
                }
            
            logger.info("Output validation passed")
            return True, {"status": "valid"}
        
        except Exception as e:
            logger.error(f"Error during output validation: {str(e)}")
            return True, {"status": "validation_error", "reason": str(e)}
    
    @staticmethod
    def _extract_context_text(retrieved_context: Dict) -> str:
        """Extract text from retrieved context"""
        chunks = retrieved_context.get("context", {}).get("context_chunks", [])
        context_text = " ".join([c.get("text", "") for c in chunks])
        return context_text.lower()

    @staticmethod
    def _extract_citation_sources(retrieved_context: Dict) -> set:
        chunks = retrieved_context.get("context", {}).get("context_chunks", [])
        return {
            str(c.get("metadata", {}).get("source", "")).lower()
            for c in chunks
            if c.get("metadata", {}).get("source")
        }

    @staticmethod
    def _parse_json_response(response: str):
        cleaned = (response or "").strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end + 1])
                except json.JSONDecodeError:
                    return None
        return None
    
    @staticmethod
    def _is_claim_supported(claim: str, context_text: str) -> bool:
        """Check if a claim is supported by context text"""
        # Simple heuristic: check if key terms from claim appear in context
        claim_words = set(re.findall(r"[a-zA-Z0-9_-]{4,}", claim.lower()))
        
        # Remove stop words
        stop_words = {
            "about", "after", "against", "also", "because", "before", "from", "have",
            "into", "must", "should", "that", "their", "there", "this", "with", "will"
        }
        claim_words = claim_words - stop_words
        
        # Check if at least 30% of claim words appear in context
        if not claim_words:
            return True
        
        matches = sum(1 for word in claim_words if word in context_text)
        coverage = matches / len(claim_words)
        
        return coverage >= 0.3
    
    @staticmethod
    def sanitize_output(response: str) -> str:
        """Remove sensitive information from response"""
        # Remove file paths
        response = re.sub(r"[A-Za-z]:\\[^\s]*", "[PATH_REDACTED]", response)
        response = re.sub(r"/[a-z0-9/_\-.]+", "[PATH_REDACTED]", response)
        
        # Remove email patterns
        response = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[EMAIL_REDACTED]", response)
        
        # Remove IP addresses
        response = re.sub(r"\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b", "[IP_REDACTED]", response)
        
        return response
