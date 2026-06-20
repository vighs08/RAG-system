# RAG Vulnerability Assessment System - Comprehensive README

## 🎯 Project Overview

This is an **enterprise-grade, production-ready RAG (Retrieval-Augmented Generation) system** for **AI-Powered Vulnerability Assessment**. It processes a massive corpus of security documents (5000+ pages) and automatically assesses vulnerabilities in user-provided code, configurations, and infrastructure descriptions.

### Key Differentiator: Not Just a Chatbot
This is a **process-driven workflow application**, not a conversational chatbot. It:
- ✅ Automatically analyzes submissions against security standards
- ✅ Generates structured JSON reports with CVSS scores
- ✅ Maps findings to NIST/MITRE/OSSTMM standards
- ✅ Provides page-level citations for all claims
- ✅ Batch processes multiple items
- ✅ Maintains audit trail and history

---

## 📋 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    USER SUBMISSION                           │
│            (Code, Config, Infrastructure)                    │
└────────────────┬────────────────────────────────────────────┘
                 │
         ┌───────▼────────┐
         │  INPUT GUARD   │ ← Security validation, injection detection
         └────────┬───────┘
                  │
    ┌─────────────▼──────────────┐
    │  RETRIEVE & RERANK         │ ← Phase 1: Vector search (recall)
    │                            │ ← Phase 2: Cohere rerank (precision)
    │  Vectors→Candidates→Top-5  │ ← Phase 3: Context assembly
    └────────────┬───────────────┘
                 │
    ┌────────────▼─────────────────────┐
    │  CHAIN-OF-THOUGHT REASONING      │
    │  + LLM GENERATION               │
    │                                 │
    │  • OpenAI GPT-4 (Primary)       │
    │  • Anthropic Claude (Fallback)  │
    │  • Gemini (Tertiary)            │
    └────────────┬────────────────────┘
                 │
         ┌───────▼──────────┐
         │  OUTPUT GUARD    │ ← Hallucination detection
         │  SANITIZATION    │ ← PII removal
         └────────┬─────────┘
                  │
         ┌────────▼────────────┐
         │  STRUCTURED REPORT  │
         │  (JSON + Citations) │
         └─────────────────────┘
```

---

## 🚀 Features

### 1. **Massive Scale & Dynamic CRUD**
- Indexes **5000+ pages** from 17 security PDFs
- Page-level metadata tagging (document ID, page number, section)
- **Dynamic document management**: Add, update, delete documents without rebuilding index
- Batch upsert/deletion functionality

### 2. **Advanced Retrieval Pipeline** (Retrieve & Rerank)
- **Phase 1**: Vector search (fast recall) - retrieves top 15 candidates
- **Phase 2**: Cross-encoder reranking (precision) - filters to top 5 using Cohere Rerank
- **Phase 3**: Context assembly with token budget constraints
- Removes noisy, irrelevant chunks before sending to LLM

### 3. **Multi-Provider LLM with Graceful Fallback**
- **Primary**: OpenAI GPT-4 (streaming-capable)
- **Fallback**: Anthropic Claude-3-Opus
- **Tertiary**: Google Gemini
- **Ultimate Fallback**: Display raw retrieved context when all providers fail
- Exponential backoff retry logic

### 4. **Security Guardrails**
- **Input validation**: Blocks prompt injections, jailbreaks, out-of-scope queries
- **Output validation**: Detects hallucinations against retrieved context
- **Sanitization**: Removes PII, paths, emails, IPs from output

### 5. **Advanced Prompting & Reasoning**
- **Chain-of-Thought (CoT)**: Multi-step reasoning for complex analysis
- **Structured JSON output**: CVSS scoring, severity levels, CWE mappings
- **Token optimization**: Compresses context, strips metadata for efficiency
- **Citation mapping**: Every claim traced to source document + page

### 6. **Workflow Automation**
- Single assessment mode
- Batch processing (unlimited submissions)
- Continuous monitoring / folder watching (extensible)
- Assessment history & audit trail

---

## 📁 Project Structure

```
rag-vulnerability-system/
├── config/
│   ├── settings.py              # Configuration, API keys, thresholds
│   └── prompts.py               # System prompts, templates, frameworks
│
├── src/
│   ├── document_processor.py    # PDF extraction, page-level chunking
│   ├── vector_store.py          # Chroma vector DB with CRUD operations
│   ├── retrieval.py             # Retrieve & Rerank pipeline
│   ├── llm_integration.py       # Multi-provider LLM with fallback
│   ├── security.py              # Input/output validation, sanitization
│   ├── prompting.py             # CoT reasoning, token optimization
│   └── workflow.py              # Main assessment workflow engine
│
├── app.py                       # Flask REST API
├── cli.py                       # Interactive CLI interface
├── initialize_system.py         # System initialization (PDF processing)
│
├── data/
│   ├── pdfs/                    # All security PDFs (17 files)
│   ├── vector_db/               # Chroma vector database (persistent)
│   └── uploads/                 # User submission storage
│
├── logs/
│   └── rag_system.log           # System logs
│
├── tests/
│   └── test_rag_system.py       # Unit & integration tests
│
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment template
└── README.md                    # This file
```

---

## 🔧 Installation & Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Set Environment Variables
```bash
cp .env.example .env
# Edit .env and add your API keys:
# - OPENAI_API_KEY (required)
# - ANTHROPIC_API_KEY (optional, for fallback)
# - COHERE_API_KEY (for reranking)
```

### 3. Initialize System (Process PDFs)
```bash
python initialize_system.py
```

This will:
- Find all PDFs in `data/pdfs/`
- Extract text with page-level metadata
- Create overlapping chunks (1000 chars with 100-char overlap)
- Embed chunks using sentence-transformers
- Index in Chroma vector database
- Verify and report statistics

Expected output:
```
Processing complete:
  - Total PDFs: 17
  - Total Pages: 5000+
  - Total Chunks: 8000+
  - Embedding Model: all-MiniLM-L6-v2
```

---

## 💻 Usage

### Option 1: CLI Interface (Interactive)
```bash
python cli.py
```

Menu options:
1. **Assess Code/Configuration** - Single vulnerability assessment
2. **Batch Assessment** - Process multiple submissions
3. **Search Documentation** - Query vector database directly
4. **System Statistics** - View index size, LLM status
5. **Manage Documents** - Add/update/delete PDFs (CRUD)
6. **View Assessment History** - See past assessments

### Option 2: REST API
```bash
python app.py
# Starts Flask server on http://localhost:5000
```

**Endpoints:**

#### POST /api/assess
Single vulnerability assessment
```bash
curl -X POST http://localhost:5000/api/assess \
  -H 'Content-Type: application/json' \
  -d '{
    "input": "def validate_user(user_id): return query(f\"SELECT * FROM users WHERE id={user_id}\")"
  }'
```

Response (example):
```json
{
  "assessment_id": "a1b2c3d4",
  "status": "completed",
  "assessment": {
    "vulnerabilities": [
      {
        "id": "vuln_1",
        "name": "SQL Injection",
        "severity": "CRITICAL",
        "cvss_score": 9.8,
        "remediation_steps": [
          {
            "step": 1,
            "action": "Use parameterized queries",
            "citation": "NIST.SP.800-53r5.pdf, page 245"
          }
        ]
      }
    ],
    "citations": [...]
  }
}
```

#### POST /api/batch-assess
Batch assessment
```bash
curl -X POST http://localhost:5000/api/batch-assess \
  -H 'Content-Type: application/json' \
  -d '{
    "submissions": [
      {"input": "Code sample 1"},
      {"input": "Code sample 2"}
    ]
  }'
```

#### GET /api/documents
List indexed documents
```bash
curl http://localhost:5000/api/documents
```

#### POST /api/documents/<doc_id>
Update document (CRUD Update)
```bash
curl -X PUT http://localhost:5000/api/documents/NIST_SP_800_53r5 \
  -H 'Content-Type: application/json' \
  -d '{"page": 42, "content": "updated content"}'
```

#### DELETE /api/documents/<doc_id>
Delete document (CRUD Delete)
```bash
curl -X DELETE http://localhost:5000/api/documents/old_document
```

#### POST /api/search
Search documentation
```bash
curl -X POST http://localhost:5000/api/search \
  -H 'Content-Type: application/json' \
  -d '{"query": "SQL injection prevention", "top_k": 10}'
```

#### GET /api/stats
System statistics
```bash
curl http://localhost:5000/api/stats
```

---

## 🔐 Security Features

### Input Validation
- ✅ Detects prompt injection patterns
- ✅ Blocks jailbreak attempts
- ✅ Enforces scope (vulnerability assessment only)
- ✅ Limits input length (max 10,000 chars)

### Output Validation
- ✅ Hallucination detection (compares claims against retrieved context)
- ✅ Fact-checking before output
- ✅ Blocks unsupported claims

### Sanitization
- ✅ Removes file paths
- ✅ Redacts email addresses
- ✅ Masks IP addresses
- ✅ Strips sensitive metadata

---

## 📊 Performance & Optimization

### Token Efficiency
- Context limited to **3,000 tokens** (max)
- Output limited to **1,500 tokens** (max)
- Estimated token usage: ~4 chars per token
- Dynamic context truncation based on budget

### Latency
- Vector search: **<100ms** (Chroma in-memory)
- Reranking: **<500ms** (Cohere API)
- LLM generation: **5-15s** (depends on API latency)
- **Total: <20s** per assessment

### Retrieval Quality
- Phase 1: 15 candidates (recall-focused)
- Phase 2: Top 5 reranked (precision-focused)
- Rerank threshold: 0.3 (30% minimum relevance)
- Reduces irrelevant context by ~67%

---

## 🛠️ Advanced Configuration

Edit `config/settings.py`:

```python
# Retrieval
RETRIEVAL_TOP_K = 15          # Initial candidates
RERANK_TOP_K = 5               # Final results
RERANK_THRESHOLD = 0.3         # Min relevance score

# Token budgets
MAX_CONTEXT_TOKENS = 3000      # Context limit
MAX_OUTPUT_TOKENS = 1500       # Output limit
BUFFER_TOKENS = 300            # Safety margin

# LLM selection
PRIMARY_LLM = "openai"         # Primary provider
ENABLE_FALLBACK = True         # Allow fallback

# Chunking
CHUNK_SIZE = 1000              # Chars per chunk
CHUNK_OVERLAP = 100            # Overlap chars
```

---

## 📈 Monitoring & Logging

All events logged to `logs/rag_system.log`:

```
[INFO] Assessment a1b2c3d4 started
[INFO] Stage 1: Input Validation - passed
[INFO] Stage 2: Component Identification - 4 components found
[INFO] Stage 3: Retrieval Pipeline - 15 candidates retrieved, 5 after reranking
[INFO] Stage 4: LLM Generation - OpenAI GPT-4 succeeded
[INFO] Stage 5: Output Validation - passed
[INFO] Assessment a1b2c3d4 completed successfully
```

System monitors:
- API failures and retries
- Fallback mode activations
- Token usage per query
- Latency metrics
- Hallucination detection events

---

## 🧪 Testing

Run unit tests:
```bash
python -m pytest tests/test_rag_system.py -v
```

Test coverage:
- ✅ Security guardrails (injection detection, validation)
- ✅ Retrieval pipeline (search, ranking, context assembly)
- ✅ LLM integration (fallback mechanisms)
- ✅ JSON output format
- ✅ Error handling

---

## 🔍 Example Assessment

**Input:**
```
API endpoint: /api/users?id=1
Method: GET
Database: MySQL
Authentication: Basic HTTP auth
No input validation
```

**Processing:**
1. ✅ Input validation passes
2. ✅ Identifies: API, Database, Authentication
3. ✅ Retrieves 15 docs on auth, SQL injection, HTTP basics
4. ✅ Reranks to top 5 most relevant
5. ✅ GPT-4 generates assessment with CoT reasoning
6. ✅ Validates against retrieved context
7. ✅ Sanitizes output

**Output:**
```json
{
  "assessment_id": "xyz789",
  "vulnerabilities": [
    {
      "name": "SQL Injection",
      "severity": "CRITICAL",
      "cvss_score": 9.8,
      "remediation_steps": [
        {
          "step": 1,
          "action": "Use parameterized queries with placeholders",
          "citation": "NIST.SP.800-53r5.pdf, page 245"
        }
      ]
    },
    {
      "name": "Weak Authentication",
      "severity": "HIGH",
      "cvss_score": 8.1,
      "remediation_steps": [...]
    }
  ]
}
```

---

## 📚 Security Standards Covered

The system references documents from:
- **NIST SP 800-53** (Security & Privacy Controls)
- **NIST SP 800-171** (Contractor Security Requirements)
- **NIST SP 800-40** (Guide to Software Vulnerability Management)
- **MITRE ATT&CK** (Tactics, Techniques, Procedures)
- **OSSTMM** (Open Source Security Testing Methodology Manual)
- **WSTG** (OWASP Web Security Testing Guide)
- **Vulnerability Assessment Literature Review**
- And 9 more security resources

---

## 🚨 Troubleshooting

### Vector Store Empty
```bash
python initialize_system.py  # Reprocess PDFs
```

### LLM API Failures
- Check `.env` file has valid API keys
- Verify rate limits not exceeded
- System will automatically fallback
- Check `logs/rag_system.log` for details

### Out of Memory
- Reduce `RETRIEVAL_TOP_K` (default: 15)
- Reduce `MAX_CONTEXT_TOKENS` (default: 3000)
- Use smaller embedding model

### Slow Performance
- Verify Chroma vector DB is persisted locally
- Check network latency to LLM APIs
- Reduce `CHUNK_SIZE` for faster search

---

## 📄 License

Educational project for AI-Powered Vulnerability Assessment

---

## 📞 Support

For issues or questions:
1. Check `logs/rag_system.log`
2. Review test cases in `tests/test_rag_system.py`
3. Verify configuration in `config/settings.py`

---

**Built with:** Python, LangChain, Chroma, Cohere Rerank, OpenAI/Anthropic/Gemini APIs
