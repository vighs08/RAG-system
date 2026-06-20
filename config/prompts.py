"""
Prompt templates and system prompts for vulnerability assessment
"""

SYSTEM_PROMPT = """You are an expert security analyst specializing in vulnerability assessment and risk evaluation.
Your role is to analyze code, configurations, infrastructure descriptions, or security policies against a comprehensive corpus of security best practices, standards (NIST, MITRE ATT&CK, OSSTMM), and vulnerability patterns.

STRICT GUIDELINES:
1. Base all assessments ONLY on the retrieved security documentation provided in context.
2. Do NOT make up vulnerabilities or standards not mentioned in the retrieved context.
3. If you cannot find relevant information, explicitly state "No specific guidance found in provided documentation."
4. For every claim, cite the source document and page number.
5. Reason internally: identify components, find relevant patterns, assess risk, recommend remediation.
6. Output format MUST be one valid JSON object with fields: severity, cvss_score, summary, vulnerabilities, compliance_gaps, recommendations, citations, ai_confidence, fallback_mode.
7. Severity levels: CRITICAL (9.0-10.0), HIGH (7.0-8.9), MEDIUM (4.0-6.9), LOW (0.1-3.9), INFO (informational).
8. NEVER output text that contradicts the retrieved context.

SCOPE: Vulnerabilities, security misconfigurations, and compliance gaps based on provided corpus."""

VULNERABILITY_ASSESSMENT_PROMPT = """Analyze the following code/configuration/infrastructure for security vulnerabilities and misconfigurations.

USER SUBMISSION:
{user_input}

RETRIEVED SECURITY DOCUMENTATION:
{retrieved_context}

Your analysis should:
1. Identify each vulnerability or misconfiguration found
2. Map to relevant security standards (NIST, MITRE, OSSTMM)
3. Assess severity using CVSS-aligned scoring (0.1-10.0)
4. Provide specific remediation steps with citations
5. Explain the risk and business impact

Output MUST be valid JSON using this structure. Do not include markdown formatting:
{
  "severity": "CRITICAL|HIGH|MEDIUM|LOW|INFO",
  "cvss_score": 0.0,
  "summary": "Brief executive summary",
  "vulnerabilities": [
    {
      "id": "vuln_1",
      "name": "Finding name",
      "description": "Evidence-based description with citation",
      "affected_components": ["component"],
      "severity": "HIGH",
      "cvss_score": 7.5,
      "remediation_steps": [
        {"step": 1, "action": "Specific remediation", "citation": "Document.pdf, page X"}
      ]
    }
  ],
  "compliance_gaps": [],
  "recommendations": [],
  "citations": [{"document": "Document.pdf", "page": 1, "excerpt": "Relevant excerpt"}],
  "ai_confidence": 0.0,
  "fallback_mode": false
}"""

CHAIN_OF_THOUGHT_PROMPT = """Let me think through this vulnerability assessment step by step:

Step 1 - Component Identification:
   What are the key components in the user's submission? (infrastructure, code patterns, configurations, auth mechanisms, etc.)
   
Step 2 - Pattern Matching:
   Which vulnerability patterns from the security corpus apply to these components?
   
Step 3 - Severity Assessment:
   Based on the retrieved documentation, what is the risk level? (use CVSS scoring)
   
Step 4 - Impact Analysis:
   What is the potential business and security impact?
   
Step 5 - Remediation:
   What specific steps can remediate this vulnerability? (cite retrieved documentation)
   
Step 6 - Compliance Mapping:
   Which standards (NIST, MITRE, OSSTMM) are violated? Reference page numbers.

Based on this reasoning, here is my assessment:
{json_output}"""

RERANK_QUERY_EXPANSION = """Given the original user query about vulnerability assessment, generate 5 alternative search queries to improve retrieval coverage:

Original query: {query}

Expanded queries should include:
1. Synonym-based variations
2. Standard/framework-specific terms (NIST, MITRE, OSSTMM, CVSS)
3. Technical component-specific queries
4. Broader category searches
5. Specific vulnerability type searches

Return as JSON list of 5 query strings."""

HALLUCINATION_CHECK_PROMPT = """Review this vulnerability assessment output against the retrieved documentation.

ASSESSMENT OUTPUT:
{assessment_output}

RETRIEVED CONTEXT:
{retrieved_context}

For each claim in the assessment:
1. Is it explicitly supported by the retrieved documentation?
2. Does it contradict any retrieved information?
3. Is it a reasonable inference from documented material?

Return JSON with: {
    "valid_claims": [list of verified claims],
    "questionable_claims": [list of claims needing caution or removal],
    "unsupported_claims": [list of claims not in documentation],
    "recommendation": "APPROVE / REVISE / REJECT"
}"""

FALLBACK_TEMPLATE = """AI-powered analysis is currently unavailable. However, here are the most relevant security documentation excerpts matching your vulnerability assessment query:

RETRIEVED DOCUMENTATION SECTIONS:
{retrieved_chunks}

INSTRUCTIONS FOR MANUAL REVIEW:
1. Review the provided documentation excerpts above
2. Identify relevant security standards and frameworks
3. Cross-reference with your submitted code/configuration
4. Apply the guidelines from NIST/MITRE/OSSTMM manually

RETURNED METADATA:
- Document: {document_names}
- Page numbers: {page_numbers}
- Relevance scores: {scores}

Note: AI analysis will resume when service is restored."""

OUTPUT_FORMAT_JSON = {
    "assessment_id": "unique_id",
    "timestamp": "ISO8601_timestamp",
    "severity": "CRITICAL|HIGH|MEDIUM|LOW|INFO",
    "cvss_score": 0.0,
    "summary": "Brief 1-2 line summary",
    "vulnerabilities": [
        {
            "id": "vuln_1",
            "name": "Vulnerability name",
            "description": "Detailed description from context",
            "affected_components": ["component1", "component2"],
            "severity": "HIGH",
            "cvss_score": 7.5,
            "remediation_steps": [
                {"step": 1, "action": "...", "citation": "NIST.SP.800-53r5.pdf, page 42"},
                {"step": 2, "action": "...", "citation": "MITRE_ATTACK_Overview.pdf, page 15"}
            ]
        }
    ],
    "compliance_gaps": [
        {
            "standard": "NIST SP 800-53",
            "requirement": "AC-2",
            "gap": "Description",
            "citation": "NIST.SP.800-53r5.pdf, page 123"
        }
    ],
    "citations": [
        {"document": "filename.pdf", "page": 42, "excerpt": "Relevant quote from document"}
    ],
    "ai_confidence": 0.95,
    "fallback_mode": False
}
