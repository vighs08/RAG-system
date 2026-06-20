"""
Prompting module with Chain-of-Thought and advanced reasoning frameworks
"""
import logging
import json
from typing import Dict, List
from config.prompts import CHAIN_OF_THOUGHT_PROMPT

logger = logging.getLogger(__name__)


class PromptingFramework:
    """Advanced prompting with CoT, structured reasoning, and token optimization"""
    
    @staticmethod
    def build_cot_prompt(user_input: str, context_chunks: List[Dict]) -> str:
        """Build Chain-of-Thought prompt for multi-step reasoning"""
        
        # Extract component info from user input
        components = PromptingFramework._identify_components(user_input)
        
        # Build structured context
        context_str = PromptingFramework._build_context_string(context_chunks)
        
        # Build CoT prompt
        cot_prompt = f"""You are performing a security vulnerability assessment using Chain-of-Thought reasoning.

USER SUBMISSION:
{user_input}

IDENTIFIED COMPONENTS:
{json.dumps(components, indent=2)}

RETRIEVED SECURITY DOCUMENTATION:
{context_str}

REASONING PROCESS (Think step-by-step):

Step 1 - Component Analysis:
- What are the architectural components? (API, database, authentication, etc.)
- What technologies/frameworks are used?
- What are the attack surfaces?

Step 2 - Pattern Matching Against Standards:
- NIST SP 800-53: Which controls are relevant?
- MITRE ATT&CK: Which techniques apply?
- OSSTMM: Which sections apply?

Step 3 - Vulnerability Identification:
- Which vulnerabilities could affect each component?
- What is the likelihood and impact?
- Reference specific documentation pages.

Step 4 - Severity Assessment:
- Calculate CVSS score (0.1-10.0)
- Determine impact: CRITICAL / HIGH / MEDIUM / LOW / INFO

Step 5 - Remediation Mapping:
- What specific steps fix each vulnerability?
- What standards/best practices apply?
- Cite documentation.

Step 6 - Compliance Gap Analysis:
- Which compliance standards are violated?
- What are the requirements from the corpus?

FINAL OUTPUT (Valid JSON):
{{
    "assessment_id": "vuln_{user_input[:8].replace(' ', '_').lower()}",
    "component_analysis": {{}},
    "vulnerabilities": [],
    "compliance_gaps": [],
    "remediation_roadmap": [],
    "ai_confidence": 0.0,
    "citations": []
}}"""
        
        return cot_prompt
    
    @staticmethod
    def _identify_components(user_input: str) -> Dict:
        """Extract components from user input"""
        components = {
            "architecture": [],
            "technologies": [],
            "authentication": None,
            "data_handling": None,
            "external_services": []
        }
        
        # Pattern matching
        if any(word in user_input.lower() for word in ["api", "rest", "graphql"]):
            components["architecture"].append("API")
        if any(word in user_input.lower() for word in ["database", "sql", "nosql", "mongo", "postgres"]):
            components["architecture"].append("Database")
        if any(word in user_input.lower() for word in ["aws", "azure", "gcp", "cloud"]):
            components["architecture"].append("Cloud")
        if any(word in user_input.lower() for word in ["kubernetes", "docker", "container"]):
            components["architecture"].append("Containerization")
        
        # Auth detection
        if any(word in user_input.lower() for word in ["jwt", "oauth", "saml", "2fa", "mfa"]):
            components["authentication"] = "OAuth/JWT/MFA detected"
        elif any(word in user_input.lower() for word in ["basic", "password", "api key"]):
            components["authentication"] = "Basic/Key authentication detected"
        
        return components
    
    @staticmethod
    def _build_context_string(context_chunks: List[Dict], max_chars: int = 4000) -> str:
        """Build optimized context string with token efficiency"""
        
        context_parts = []
        char_count = 0
        
        for i, chunk in enumerate(context_chunks, 1):
            text = chunk.get("text", "")
            metadata = chunk.get("metadata", {})
            score = chunk.get("relevance_score", 0)
            
            # Truncate and clean
            text = PromptingFramework._clean_text(text, max_length=500)
            
            part = f"[Doc {i}] {metadata.get('source', 'Unknown')} (p.{metadata.get('page', '?')}, relevance: {score:.2f})\n{text}\n"
            
            if char_count + len(part) <= max_chars:
                context_parts.append(part)
                char_count += len(part)
            else:
                logger.info(f"Context truncated at {len(context_parts)} chunks ({char_count} chars)")
                break
        
        return "\n---\n".join(context_parts) if context_parts else "[No context retrieved]"
    
    @staticmethod
    def _clean_text(text: str, max_length: int = 500) -> str:
        """Clean and optimize text for token efficiency"""
        # Remove extra whitespace
        text = " ".join(text.split())
        
        # Remove special characters (but keep structure)
        text = text.replace("\x00", "").replace("\ufffd", "")
        
        # Truncate
        if len(text) > max_length:
            text = text[:max_length] + "..."
        
        return text
    
    @staticmethod
    def build_output_instruction_prompt() -> str:
        """Build prompt for structured JSON output"""
        return """You MUST output ONLY valid JSON with this exact structure:
{
    "assessment_id": "unique_identifier",
    "timestamp": "ISO8601_timestamp",
    "query": "original_query",
    "vulnerabilities": [
        {
            "id": "vuln_1",
            "name": "Vulnerability Name",
            "description": "Detailed description (cite documentation)",
            "affected_components": ["component1", "component2"],
            "severity": "HIGH",
            "cvss_score": 7.5,
            "cwe_id": "CWE-xxx",
            "remediation_steps": [
                {
                    "step": 1,
                    "action": "Specific action",
                    "citation": "Document.pdf, page X"
                }
            ]
        }
    ],
    "compliance_gaps": [
        {
            "standard": "NIST SP 800-53",
            "requirement": "AC-2",
            "description": "Gap description",
            "citation": "NIST.SP.800-53r5.pdf, page X"
        }
    ],
    "recommendations": [
        {
            "priority": "CRITICAL",
            "action": "Action to take",
            "expected_impact": "Risk reduction"
        }
    ],
    "statistics": {
        "total_vulnerabilities": 0,
        "critical_count": 0,
        "high_count": 0,
        "medium_count": 0,
        "low_count": 0
    },
    "citations": [
        {"document": "filename.pdf", "page": 42, "excerpt": "Relevant quote"}
    ],
    "ai_confidence": 0.95,
    "fallback_mode": false
}

IMPORTANT:
- Every claim must be cited to a specific page and document
- CVSS scores must be 0.1-10.0
- Severity must be: CRITICAL, HIGH, MEDIUM, LOW, or INFO
- Do NOT make up standards or documentation not in the corpus
- Return ONLY valid JSON, no markdown or explanation"""
    
    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Estimate token count (1 token ≈ 4 chars)"""
        return len(text) // 4
    
    @staticmethod
    def optimize_context(chunks: List[Dict], target_tokens: int = 3000) -> List[Dict]:
        """Optimize chunks to fit within token budget"""
        optimized = []
        token_count = 0
        
        for chunk in chunks:
            text = chunk.get("text", "")
            chunk_tokens = PromptingFramework.estimate_tokens(text)
            
            if token_count + chunk_tokens <= target_tokens:
                optimized.append(chunk)
                token_count += chunk_tokens
            else:
                break
        
        logger.info(f"Optimized to {len(optimized)} chunks (~{token_count} tokens)")
        return optimized
