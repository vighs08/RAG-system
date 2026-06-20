# System Architecture Document
# RAG Vulnerability Assessment System

## 1. DOCUMENT INGESTION LAYER

### PDF Processing (document_processor.py)
```
PDFs (5000+ pages) 
  ↓
Extract text per page
  ↓
Create overlapping chunks (1000 chars, 100-char overlap)
  ↓
Add metadata (doc_id, page_num, chunk_num)
  ↓
Format for batch insertion
  ↓
8000+ chunks ready
```

Key Features:
- Page-level indexing for precise citations
- Overlapping chunks maintain context continuity
- Metadata tagging enables CRUD operations
- Failed PDFs logged separately

---

## 2. VECTOR DATABASE LAYER

### Chroma Vector Store (vector_store.py)
```
Chunks + Embeddings
  ↓
Chroma Vector Database
  ├─ Collection: vulnerability_docs
  ├─ Embedding Model: all-MiniLM-L6-v2 (384-dim)
  ├─ Distance Metric: cosine similarity
  └─ Persistence: parquet format on disk

CRUD Operations:
✓ CREATE - add new documents
✓ READ  - search & retrieve
✓ UPDATE - upsert (update or insert)
✓ DELETE - remove by ID or metadata
```

Indexes all 17 PDFs:
- 8,000+ chunks total
- Instant search (<100ms)
- In-memory caching for speed
- Persistent storage on disk

---

## 3. RETRIEVAL PIPELINE (Retrieve & Rerank)

### Phase 1: Initial Vector Search (Recall-focused)
```
Query: "How to prevent SQL injection?"
  ↓
Generate embedding (384-dim vector)
  ↓
ANN search in Chroma
  ↓
Return Top-15 candidates (by cosine similarity)
  ↓
Typical scores: 0.70 - 0.95
```

Optimized for:
- High recall (catch all relevant docs)
- Speed (<100ms)
- Multiple result candidates for reranking

### Phase 2: Cross-Encoder Reranking (Precision-focused)
```
Top-15 candidates
  ↓
Cohere Rerank API
  ├─ Model: rerank-english-v2.0
  ├─ Query + each document → relevance score
  └─ Sort by relevance
  ↓
Apply threshold (min 0.3)
  ↓
Return Top-5 most relevant (~67% noise reduction)
```

Benefits:
- Removes irrelevant but high-scoring chunks
- Better context for LLM
- Reduces hallucinations
- Reduces token usage

### Phase 3: Context Assembly
```
Top-5 reranked results
  ↓
Estimate token count (1 token ≈ 4 chars)
  ↓
Add chunks until budget exhausted (3000 tokens max)
  ↓
Extract citations (doc, page, score)
  ↓
Format context for prompt
  ↓
Final context ready
```

Token Management:
- Context limit: 3,000 tokens
- Output limit: 1,500 tokens
- Buffer: 300 tokens
- ~4,800 token total budget per query

---

## 4. PROMPT ENGINEERING LAYER

### Chain-of-Thought Reasoning (prompting.py)
```
User Input → Component Identification
               ↓
            Pattern Matching
               ↓
            Severity Assessment
               ↓
            Impact Analysis
               ↓
            Remediation Steps
               ↓
            Compliance Mapping
               ↓
            Final Structured Output
```

Key Features:
- Step-by-step reasoning
- Citation generation at each step
- CVSS-aligned scoring
- Compliance mapping to standards

### System Prompt
```
Role: Expert security analyst specializing in vulnerability assessment

Persona:
- Analyzes code against security best practices
- Maps findings to NIST/MITRE/OSSTMM
- Provides CVSS-aligned severity scores
- Citations for every claim

Constraints:
- Only answer based on retrieved documentation
- No made-up vulnerabilities
- Cite specific pages
- Output valid JSON only
```

---

## 5. LLM INTEGRATION LAYER

### Multi-Provider Architecture (llm_integration.py)

```
Assessment Request
  ↓
Try Primary Provider (OpenAI GPT-4)
  ├─ Exponential backoff retry
  ├─ 30-second timeout
  └─ If fails → Try Fallback
      ↓
Try Fallback Provider (Anthropic Claude)
  ├─ Exponential backoff retry
  ├─ 30-second timeout
  └─ If fails → Try Tertiary
      ↓
Try Tertiary Provider (Google Gemini)
  ├─ Exponential backoff retry
  ├─ 30-second timeout
  └─ If fails → Ultimate Fallback
      ↓
Graceful Fallback Mode
  ├─ Display raw retrieved chunks
  ├─ Show citations and metadata
  └─ Inform user of offline AI
```

Provider Configuration:
- OpenAI: gpt-4-turbo-preview
- Anthropic: claude-3-opus-20240229
- Gemini: gemini-1.5-pro
- Retry: 2 attempts with exponential backoff
- Timeout: 30 seconds per request

Error Handling:
```python
try:
    response = openai_client.chat.completions.create(...)
except (Timeout, RateLimitError, APIError):
    try:
        response = anthropic_client.messages.create(...)
    except:
        return raw_context_fallback()
```

---

## 6. SECURITY GUARDRAILS

### Input Validation (security.py)
```
User Input
  ├─ Empty check
  ├─ Length check (max 10,000 chars)
  ├─ Prompt injection detection
  ├─ Jailbreak pattern detection
  ├─ Out-of-scope query check
  └─ Malicious URL detection

Injection Patterns Blocked:
- "ignore previous instructions"
- "you are now operating as"
- "pretend you are"
- "override guidelines"
- "disregard policy"
```

### Output Validation
```
LLM Response
  ├─ Valid JSON check
  ├─ Hallucination detection
  │  └─ Compare claims against retrieved context
  ├─ Fact verification
  └─ Block unsupported claims

Claim Scoring:
- Supported: Keep
- Questionable: Flag
- Unsupported: Remove
```

### Sanitization
```
Final Output
  ├─ Remove file paths
  ├─ Redact email addresses
  ├─ Mask IP addresses
  ├─ Strip internal URLs
  └─ Remove sensitive metadata
```

---

## 7. WORKFLOW ORCHESTRATION (workflow.py)

### Single Assessment Workflow
```
1. INPUT VALIDATION
   ✓ Check for injections
   ✓ Validate scope
   ✓ Check length limits

2. COMPONENT IDENTIFICATION
   ✓ Extract architecture components
   ✓ Identify technologies
   ✓ Detect auth mechanisms

3. RETRIEVE & RERANK
   ✓ Vector search (15 candidates)
   ✓ Rerank (top 5)
   ✓ Assemble context

4. LLM GENERATION
   ✓ Build CoT prompt
   ✓ Call primary LLM
   ✓ Handle fallback if needed

5. OUTPUT VALIDATION
   ✓ Check for hallucinations
   ✓ Verify against context
   ✓ Sanitize output

6. RETURN RESULT
   ✓ Structured JSON
   ✓ Citations & references
   ✓ Assessment history logged
```

### Batch Processing Workflow
```
Multiple submissions
  ↓
For each submission:
  ├─ Execute single assessment workflow
  ├─ Collect results
  └─ Update statistics
  ↓
Summary report
  ├─ Total items: X
  ├─ Critical: X
  ├─ High: X
  ├─ Medium: X
  └─ Low: X
```

---

## 8. API LAYER (app.py)

### REST Endpoints

```
GET /health
  Response: System status, stats

POST /api/assess
  Input: { "input": "code/config" }
  Output: Structured assessment JSON

POST /api/batch-assess
  Input: { "submissions": [...] }
  Output: Batch summary + individual assessments

GET /api/documents
  Response: Index statistics

POST /api/documents/<id>
  Input: { "page": 10, "content": "..." }
  Operation: CRUD Update

DELETE /api/documents/<id>
  Operation: CRUD Delete

POST /api/search
  Input: { "query": "...", "top_k": 10 }
  Output: Search results with citations

GET /api/history?limit=10
  Response: Assessment history

GET /api/stats
  Response: System statistics
```

---

## 9. DEPLOYMENT ARCHITECTURE

### Local Development
```
┌────────────────────────────────────┐
│  Developer Machine                 │
├────────────────────────────────────┤
│ • Python 3.9+                      │
│ • 8GB+ RAM                         │
│ • SSD storage                      │
│ • Internet connection (APIs)       │
├────────────────────────────────────┤
│ Chroma Vector DB (local)           │
│ • ~500MB disk space                │
│ • Persistent storage               │
└────────────────────────────────────┘
```

### Production Deployment
```
┌─────────────────────────────────────┐
│  Server (Cloud/On-Premise)          │
├─────────────────────────────────────┤
│ • Python 3.9+ (containerized)       │
│ • 16GB+ RAM recommended             │
│ • 1TB+ SSD for vectors              │
│ • High-speed network (APIs)         │
├─────────────────────────────────────┤
│ Nginx/Load Balancer                 │
│  ↓                                  │
│ Flask App (gunicorn workers)        │
│  ↓                                  │
│ Chroma Vector DB (persistent)       │
│  ↓                                  │
│ External APIs                       │
│  • OpenAI                           │
│  • Anthropic                        │
│  • Cohere                           │
└─────────────────────────────────────┘
```

---

## 10. DATA FLOW DIAGRAM

```
┌─────────────────────────────────────────────────────────────┐
│                    USER SUBMISSION                           │
│              (Code/Config/Infrastructure)                    │
└────────────────────┬────────────────────────────────────────┘
                     │
         ┌───────────▼──────────────┐
         │  SECURITY GUARDRAILS     │
         │  • Injection detection   │
         │  • Scope validation      │
         │  • Length check          │
         └───────────┬──────────────┘
                     │
    ┌────────────────▼──────────────────┐
    │  COMPONENT IDENTIFICATION         │
    │  • Architecture components        │
    │  • Technologies                   │
    │  • Auth mechanisms                │
    └────────────────┬──────────────────┘
                     │
    ┌────────────────▼───────────────────────┐
    │  RETRIEVE & RERANK PIPELINE            │
    │                                        │
    │  1. Vector Search                      │
    │     ↓ 15 candidates                    │
    │  2. Cohere Rerank                      │
    │     ↓ Top 5 results                    │
    │  3. Context Assembly                   │
    │     ↓ Budget: 3000 tokens              │
    │                                        │
    └────────────────┬───────────────────────┘
                     │
    ┌────────────────▼──────────────────────┐
    │  CHAIN-OF-THOUGHT REASONING           │
    │                                       │
    │  • Component analysis                 │
    │  • Pattern matching                   │
    │  • Severity assessment                │
    │  • Impact analysis                    │
    │  • Remediation mapping                │
    │  • Compliance analysis                │
    │                                       │
    │  LLM Provider                         │
    │  ├─ OpenAI GPT-4 (primary)           │
    │  ├─ Anthropic Claude (fallback)      │
    │  └─ Gemini (tertiary)                │
    │                                       │
    └────────────────┬──────────────────────┘
                     │
         ┌───────────▼──────────────┐
         │  OUTPUT VALIDATION       │
         │  • Hallucination check   │
         │  • Fact verification     │
         │  • PII sanitization      │
         └───────────┬──────────────┘
                     │
         ┌───────────▼──────────────────┐
         │  STRUCTURED REPORT           │
         │                              │
         │  {                           │
         │    "assessment_id": "...",  │
         │    "vulnerabilities": [...] │
         │    "citations": [...],       │
         │    "compliance_gaps": [...], │
         │    "remediation": [...],     │
         │    "ai_confidence": 0.95     │
         │  }                           │
         │                              │
         └──────────────────────────────┘
```

---

## 11. PERFORMANCE METRICS

### Latency Breakdown
```
Total: <20 seconds per assessment

Component Breakdown:
- Input Validation:      <10ms
- Vector Search:         <100ms
- Reranking (Cohere):    <500ms
- LLM Generation:        5-15 seconds (depends on API)
- Output Validation:     <100ms
- Serialization:         <50ms

Total: ~6-16 seconds (typical)
```

### Token Usage
```
Per Assessment:
- Context assembled:     ~600-1000 tokens
- Prompt overhead:       ~500 tokens
- LLM generation:        ~200-500 tokens
- Total:                 ~1300-2000 tokens

Cost (OpenAI GPT-4):
- Input:  $0.03 / 1K tokens  = $0.39-$0.60 per 1K tokens
- Output: $0.06 / 1K tokens  = $0.12-$0.30 per 1K tokens
- Average: $0.50-$0.90 per assessment
```

### Scalability
```
Single server (16GB RAM):
- Concurrent assessments: 10-20
- Throughput: 100+ assessments/hour
- Batch size: 50-100 items
- Vector DB: 8000+ documents searchable

Scaling:
- Add workers (gunicorn): Linear throughput increase
- Shared Chroma (Pinecone): Multi-region deployment
- Caching layer: Reduce redundant searches
```

---

## 12. FAILURE MODES & RECOVERY

### Vector Database Offline
```
Status: Vector search unavailable
Impact: Cannot retrieve documentation
Fallback: Return error, ask user to retry
Recovery: Service manager auto-restarts
```

### LLM API Failures
```
Flow:
1. Primary (OpenAI) fails
   → Try fallback (Anthropic)
   → If fails, try tertiary (Gemini)
   → If all fail, return raw context

Mode: Graceful degradation
User sees: Retrieved documentation + warning
Alert: Logged in logs/rag_system.log
```

### Network Timeout
```
Retry Logic:
- Exponential backoff
- Max 2 attempts
- Timeout: 30 seconds per request
- Circuit breaker: Disable provider if 3 consecutive failures
```

---

## 13. SECURITY ARCHITECTURE

```
┌─────────────────────────────────────┐
│   INPUT LAYER                       │
│  ┌──────────────────────────────┐   │
│  │ 1. Injection Detection       │   │
│  │    - Regex patterns          │   │
│  │    - Keyword blocklist       │   │
│  │ 2. Scope Validation          │   │
│  │    - Domain check            │   │
│  │ 3. Length Limits             │   │
│  │    - Max 10KB                │   │
│  └──────────────────────────────┘   │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│   PROCESSING LAYER                  │
│  ┌──────────────────────────────┐   │
│  │ 1. Context Window Control    │   │
│  │    - Token budgets           │   │
│  │ 2. Prompt Boundary           │   │
│  │    - System message isolation │   │
│  │ 3. Error Boundaries          │   │
│  │    - No stack traces to user  │   │
│  └──────────────────────────────┘   │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│   OUTPUT LAYER                      │
│  ┌──────────────────────────────┐   │
│  │ 1. Hallucination Detection   │   │
│  │    - Claim verification      │   │
│  │ 2. PII Sanitization          │   │
│  │    - Paths, emails, IPs      │   │
│  │ 3. Output Filtering          │   │
│  │    - Remove unverified data  │   │
│  └──────────────────────────────┘   │
└─────────────────────────────────────┘
```

---

End of Architecture Document
