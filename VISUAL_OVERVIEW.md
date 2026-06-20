# VISUAL SYSTEM OVERVIEW

## 🎯 Complete System Data Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           USER SUBMISSION                               │
│              "Check this code for vulnerabilities"                      │
│              or "Assess this configuration"                             │
└─────────────────────┬───────────────────────────────────────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────────┐
        │  INPUT VALIDATION (security.py)     │
        ├─────────────────────────────────────┤
        │ ✓ Check for injections              │
        │ ✓ Validate scope (vuln-only)        │
        │ ✓ Check length (max 10KB)           │
        │ ✓ Block malicious patterns          │
        └──────────────┬──────────────────────┘
                       │
                   PASS? YES
                       │
                       ▼
        ┌─────────────────────────────────────┐
        │  COMPONENT IDENTIFICATION           │
        │  (prompting.py)                     │
        ├─────────────────────────────────────┤
        │ • Architecture: API, Database, etc. │
        │ • Technologies: AWS, Kubernetes     │
        │ • Auth: OAuth, JWT, Basic Auth      │
        │ • Data handling: Encryption, etc.   │
        └──────────────┬──────────────────────┘
                       │
                       ▼
        ┌────────────────────────────────────────────────┐
        │   RETRIEVE & RERANK PIPELINE (retrieval.py)   │
        │                                                │
        │  Phase 1: VECTOR SEARCH                       │
        │  ┌──────────────────────────────────────┐     │
        │  │ Query → Embedding (384-dim)         │     │
        │  │ ↓                                    │     │
        │  │ Search Chroma DB (cosine similarity)│     │
        │  │ ↓                                    │     │
        │  │ Top 15 candidates (scores: 0.7-0.9)│     │
        │  └──────────────────────────────────────┘     │
        │                                                │
        │  Phase 2: COHERE RERANKING                    │
        │  ┌──────────────────────────────────────┐     │
        │  │ 15 candidates → Rerank API           │     │
        │  │ ↓                                    │     │
        │  │ Sort by relevance score              │     │
        │  │ ↓                                    │     │
        │  │ Apply threshold (0.3 min)            │     │
        │  │ ↓                                    │     │
        │  │ Top 5 high-quality results           │     │
        │  │ (~67% noise reduction)               │     │
        │  └──────────────────────────────────────┘     │
        │                                                │
        │  Phase 3: CONTEXT ASSEMBLY                    │
        │  ┌──────────────────────────────────────┐     │
        │  │ 5 reranked results                   │     │
        │  │ ↓                                    │     │
        │  │ Estimate tokens per chunk            │     │
        │  │ ↓                                    │     │
        │  │ Add chunks until budget (3K tokens)  │     │
        │  │ ↓                                    │     │
        │  │ Extract citations (doc, page)        │     │
        │  │ ↓                                    │     │
        │  │ Final optimized context ready        │     │
        │  └──────────────────────────────────────┘     │
        │                                                │
        └──────────────┬───────────────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────────────┐
        │   CHAIN-OF-THOUGHT REASONING                │
        │   (prompting.py + llm_integration.py)       │
        │                                              │
        │   Step 1: Component Analysis                │
        │   ↓ Identify attack surfaces                │
        │   Step 2: Pattern Matching                  │
        │   ↓ Map to NIST/MITRE/OSSTMM standards     │
        │   Step 3: Severity Assessment               │
        │   ↓ Calculate CVSS score (0.1-10.0)        │
        │   Step 4: Impact Analysis                   │
        │   ↓ Business & security impact             │
        │   Step 5: Remediation Mapping               │
        │   ↓ Cite documentation pages               │
        │   Step 6: Compliance Analysis               │
        │   ↓ Standards violations                    │
        │                                              │
        │   LLM Provider Selection:                    │
        │   ┌────────────────────────────────────┐   │
        │   │ Try: OpenAI GPT-4 (Primary)        │   │
        │   │      ↓ FAIL                         │   │
        │   │ Try: Anthropic Claude (Fallback)   │   │
        │   │      ↓ FAIL                         │   │
        │   │ Try: Google Gemini (Tertiary)      │   │
        │   │      ↓ FAIL                         │   │
        │   │ Fallback: Return raw context       │   │
        │   └────────────────────────────────────┘   │
        └──────────────┬───────────────────────────┘
                       │
                       ▼
        ┌─────────────────────────────────────┐
        │  OUTPUT VALIDATION (security.py)    │
        ├─────────────────────────────────────┤
        │ ✓ Parse JSON                        │
        │ ✓ Detect hallucinations             │
        │ ✓ Verify claims vs context          │
        │ ✓ Remove unsupported claims         │
        │ ✓ Sanitize (remove PII/paths/IPs)   │
        └──────────────┬──────────────────────┘
                       │
                       ▼
        ┌─────────────────────────────────────┐
        │  STRUCTURED JSON REPORT             │
        ├─────────────────────────────────────┤
        │ {                                   │
        │   "assessment_id": "a1b2c3d4",     │
        │   "vulnerabilities": [              │
        │     {                               │
        │       "name": "SQL Injection",      │
        │       "severity": "CRITICAL",       │
        │       "cvss_score": 9.8,           │
        │       "remediation_steps": [        │
        │         {                           │
        │           "action": "Use params",   │
        │           "citation": "NIST...p245"│
        │         }                           │
        │       ]                             │
        │     }                               │
        │   ],                                │
        │   "citations": [...]                │
        │ }                                   │
        └─────────────────────────────────────┘
```

---

## 🗂️ Module Dependency Graph

```
┌─────────────────────────────────────────────────────────────┐
│                   API & CLI Entry Points                    │
│                 (app.py, cli.py, main)                      │
└────────────────┬─────────────────┬──────────────────────────┘
                 │                 │
        ┌────────▼─────────┐      ┌▼────────────────────┐
        │  Flask REST API  │      │ Interactive CLI     │
        │  • POST /assess  │      │ • Menu 1-7 options  │
        │  • batch-assess  │      │ • Single/Batch mode │
        │  • search        │      │ • History viewer    │
        │  • CRUD docs     │      │ • Manual search     │
        └────────┬─────────┘      └─────────┬──────────┘
                 │                          │
                 └──────────────┬───────────┘
                                │
                 ┌──────────────▼────────────────┐
                 │   WORKFLOW ORCHESTRATION      │
                 │  (workflow.py)                │
                 │                              │
                 │ VulnerabilityAssessment      │
                 │ Workflow class               │
                 │                              │
                 │ • assess_vulnerability()    │
                 │ • batch_assess()            │
                 │ • get_assessment_history()  │
                 │ • update_document()         │
                 └──────────────┬───────────────┘
                                │
                ┌───────────────┼───────────────┬────────────────┐
                │               │               │                │
    ┌───────────▼─────┐ ┌──────▼────────┐ ┌──▼──────────┐ ┌────▼────────────┐
    │  RETRIEVAL      │ │  LLM          │ │  SECURITY   │ │  PROMPTING      │
    │  (retrieval.py) │ │  (llm_integ.) │ │ (security.) │ │ (prompting.py)  │
    │                 │ │               │ │             │ │                 │
    │ • retrieve()    │ │ • call_openai │ │ • validate  │ │ • build_cot()   │
    │ • rerank()      │ │ • call_anthro │ │   _input    │ │ • estimate      │
    │ • assemble()    │ │ • generate    │ │ • validate  │ │   _tokens       │
    └────────┬────────┘ │   _assess()   │ │   _output   │ │ • optimize      │
             │          │ • fallback    │ │ • sanitize  │ │   _context      │
             │          └────────┬──────┘ └──────┬──────┘ └────┬────────────┘
             │                   │               │             │
             └────────┬──────────┼───────────────┴─────────────┘
                      │          │
        ┌─────────────▼──┐   ┌────▼─────────────────┐
        │ VECTOR STORE   │   │ CONFIG               │
        │ (vector_store) │   │ (config/settings.py) │
        │                │   │ (config/prompts.py)  │
        │ • add()        │   │                      │
        │ • search()     │   │ • API keys           │
        │ • upsert()     │   │ • Thresholds         │
        │ • delete()     │   │ • Prompts            │
        │                │   │ • Models             │
        └────────┬───────┘   └──────────────────────┘
                 │
        ┌────────▼──────────────┐
        │  DOCUMENT PROCESSOR   │
        │  (document_proc.py)   │
        │                       │
        │ • extract_pdf()       │
        │ • chunk_text()        │
        │ • process_all()       │
        └────────┬──────────────┘
                 │
        ┌────────▼──────────────┐
        │  CHROMA VECTOR DB     │
        │  (data/vector_db/)    │
        │                       │
        │ • 8000+ chunks        │
        │ • Persistent storage  │
        │ • 384-dim embeddings  │
        └───────────────────────┘
```

---

## 🔄 Assessment Workflow States

```
START
  │
  ▼
INPUT_VALIDATION
  │ PASS
  ▼
COMPONENT_IDENTIFICATION
  │
  ▼
RETRIEVAL_PHASE
  │ 15 candidates
  ▼
RERANKING_PHASE
  │ Top 5 results
  ▼
CONTEXT_ASSEMBLY
  │ Budget: 3K tokens
  ▼
LLM_GENERATION
  │ Primary: OpenAI
  │ Fallback: Claude
  │ Tertiary: Gemini
  │ Ultimate: Raw context
  ▼
OUTPUT_VALIDATION
  │
  ▼
SANITIZATION
  │
  ▼
COMPLETION
  │
  ├─→ Store in history
  ├─→ Log results
  └─→ Return to user

ERROR PATH:
  │
  VALIDATION_FAILED ──→ Return error + message
  │
  RETRIEVAL_FAILED ──→ Return error
  │
  LLM_FAILED ──→ Return raw context (fallback mode)
  │
  VALIDATION_ERROR ──→ Flag but proceed with caution
```

---

## 📊 Token & Performance Budget

```
Query: "Check this code for vulnerabilities"

TOKEN BUDGET: 4,800 total
├─ Context limit: 3,000 tokens (max retrieved docs)
├─ Prompt overhead: ~500 tokens (system prompt + task)
├─ Generation: ~200-500 tokens (LLM output)
└─ Buffer: 300 tokens (safety margin)

TYPICAL USAGE:
┌─────────────────────────────────────┐
│ Example Assessment                  │
├─────────────────────────────────────┤
│ Input validation:        < 10 ms    │
│ Component ID:            < 50 ms    │
│ Vector search:           < 100 ms   │
│ Cohere rerank:           < 500 ms   │
│ Context assembly:        < 100 ms   │
│ Prompt building:         < 100 ms   │
│ LLM generation:          5-15 sec   │
│ Output validation:       < 100 ms   │
│ Serialization:           < 50 ms    │
├─────────────────────────────────────┤
│ TOTAL:                   6-16 sec   │
└─────────────────────────────────────┘

COST ESTIMATE (OpenAI GPT-4):
Input tokens:  ~1,000 × $0.03/1K = $0.03
Output tokens: ~300 × $0.06/1K = $0.02
Total per query: ~$0.05-0.09
Per batch (50 items): ~$2.50-4.50
```

---

## 🔐 Security Layers

```
┌────────────────────────────────────────┐
│  LAYER 1: INPUT SECURITY               │
├────────────────────────────────────────┤
│ • Length validation (max 10KB)          │
│ • Prompt injection detection (6 patterns)
│ • Jailbreak attempt blocking            │
│ • Out-of-scope query filtering          │
│ • Malicious URL detection               │
└────────────────────────────────────────┘
              │
              ▼
┌────────────────────────────────────────┐
│  LAYER 2: PROCESSING SECURITY          │
├────────────────────────────────────────┤
│ • Context window isolation              │
│ • System message boundary               │
│ • Rate limiting per IP                  │
│ • Timeout protection (30s)              │
│ • Error boundary containment            │
└────────────────────────────────────────┘
              │
              ▼
┌────────────────────────────────────────┐
│  LAYER 3: OUTPUT SECURITY              │
├────────────────────────────────────────┤
│ • JSON format validation                │
│ • Hallucination detection               │
│ • Claim verification (30% coverage)     │
│ • Unsupported claim removal             │
│ • PII redaction (emails, paths, IPs)    │
└────────────────────────────────────────┘
              │
              ▼
┌────────────────────────────────────────┐
│  LAYER 4: STORAGE SECURITY             │
├────────────────────────────────────────┤
│ • Encrypted vector DB                  │
│ • Access control                        │
│ • Audit logging                         │
│ • Data retention policy                 │
└────────────────────────────────────────┘
```

---

## 📈 Scalability Diagram

```
SINGLE SERVER (16GB RAM):
┌──────────────────────────────────────┐
│ Flask App (1 process, 4 workers)     │
│ • Concurrent connections: 10-20      │
│ • Throughput: 100+ assessments/hour   │
│ • Latency: <20s per assessment       │
│ • Memory: ~2GB per worker            │
└──────────────────────────────────────┘

MULTI-SERVER (Load Balanced):
┌──────────────────────────────────────┐
│ Nginx Load Balancer                  │
│          ↓                           │
│ ┌────────┴────────┐                 │
│ ▼                ▼                   │
│ Server 1         Server 2            │
│ (Flask App)      (Flask App)         │
│ • 4 workers      • 4 workers         │
│ • 100 req/hr     • 100 req/hr        │
│          ↓                           │
│ ┌────────┴────────┐                 │
│ ▼                                    │
│ Shared Chroma VectorDB (cloud)       │
│ • Pinecone / Milvus / others         │
│ • Multi-region replication           │
│                                       │
│ Total Throughput: 200+ assessments/hr│
└──────────────────────────────────────┘

KUBERNETES DEPLOYMENT:
┌──────────────────────────────────────┐
│ API Gateway                          │
│          ↓                           │
│ ┌────────┬────────┬────────┐         │
│ ▼        ▼        ▼        ▼         │
│ Pod 1    Pod 2    Pod 3    Pod N     │
│ (RAG)    (RAG)    (RAG)    (RAG)     │
│          ↓ ↓ ↓ ↓                    │
│ Shared Vector DB (Pinecone)         │
│                                       │
│ Autoscaling: 1-100 pods              │
│ Total Throughput: 10,000+/hr (cloud)│
└──────────────────────────────────────┘
```

---

End of Visual Overview
