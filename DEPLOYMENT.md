# DEPLOYMENT & PRODUCTION GUIDE

## Pre-Deployment Checklist

- [ ] All PDFs copied to `data/pdfs/`
- [ ] `initialize_system.py` run successfully
- [ ] `.env` file created with API keys
- [ ] `requirements.txt` dependencies installed
- [ ] Tests passing: `python -m pytest tests/`
- [ ] Health check passing: `curl http://localhost:5000/health`

---

## Local Development Setup

### 1. Clone/Extract Project
```bash
cd rag-vulnerability-system
```

### 2. Create Virtual Environment
```bash
python -m venv venv

# Activate
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment
```bash
cp .env.example .env
# Edit .env with your API keys
```

### 5. Initialize System
```bash
python initialize_system.py

# Expected output:
# ✓ Processed 17 PDFs
# ✓ Created 8000+ chunks
# ✓ Indexed in vector store
# ✓ System ready!
```

### 6. Run Locally

**Option A: CLI Interface**
```bash
python cli.py
```

**Option B: REST API**
```bash
python app.py
# Runs on http://localhost:5000
```

---

## Production Deployment (Docker)

### Create Dockerfile
```dockerfile
FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy project
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Initialize system
RUN python initialize_system.py

# Expose API
EXPOSE 5000

# Run app
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "app:app"]
```

### Build & Run
```bash
# Build
docker build -t rag-vulnerability-system:latest .

# Run
docker run -d \
  -p 5000:5000 \
  -e OPENAI_API_KEY=sk-... \
  -e ANTHROPIC_API_KEY=sk-ant-... \
  -e COHERE_API_KEY=... \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  rag-vulnerability-system:latest
```

---

## Cloud Deployment (AWS)

### Using AWS ECS (Elastic Container Service)

1. **Push to ECR**
```bash
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin 123456789.dkr.ecr.us-east-1.amazonaws.com

docker tag rag-vulnerability-system:latest 123456789.dkr.ecr.us-east-1.amazonaws.com/rag-system:latest

docker push 123456789.dkr.ecr.us-east-1.amazonaws.com/rag-system:latest
```

2. **Create ECS Task Definition**
```json
{
  "family": "rag-vulnerability-system",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "1024",
  "memory": "2048",
  "containerDefinitions": [
    {
      "name": "rag-system",
      "image": "123456789.dkr.ecr.us-east-1.amazonaws.com/rag-system:latest",
      "portMappings": [{
        "containerPort": 5000,
        "hostPort": 5000,
        "protocol": "tcp"
      }],
      "environment": [
        {
          "name": "OPENAI_API_KEY",
          "value": "sk-..."
        },
        {
          "name": "ANTHROPIC_API_KEY",
          "value": "sk-ant-..."
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/rag-system",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

3. **Create ECS Service**
```bash
aws ecs create-service \
  --cluster default \
  --service-name rag-vulnerability-system \
  --task-definition rag-vulnerability-system \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-123],securityGroups=[sg-123],assignPublicIp=ENABLED}"
```

---

## Monitoring & Logging

### Application Logs
```bash
# View logs
tail -f logs/rag_system.log

# Check error rate
grep ERROR logs/rag_system.log | wc -l

# Track assessments
grep "Assessment.*completed" logs/rag_system.log | wc -l
```

### System Metrics
```bash
# CPU & Memory
htop

# Disk usage
du -sh data/vector_db/

# Network connections
netstat -an | grep 5000
```

### Health Monitoring
```bash
# Check system health
curl http://localhost:5000/health

# Response:
# {
#   "status": "healthy",
#   "stats": {...}
# }
```

---

## Backup & Recovery

### Backup Vector Database
```bash
# Backup strategy
tar -czf backup_vector_db_$(date +%Y%m%d).tar.gz data/vector_db/

# Restore
tar -xzf backup_vector_db_*.tar.gz
```

### Backup Assessment History
```bash
# Export assessments
sqlite3 assessments.db ".dump" > backup_assessments_$(date +%Y%m%d).sql

# Restore
sqlite3 assessments.db < backup_assessments_*.sql
```

---

## Scaling Strategy

### Horizontal Scaling (Multiple Workers)

**Option 1: Gunicorn Workers**
```bash
gunicorn \
  --bind 0.0.0.0:5000 \
  --workers 8 \
  --worker-class sync \
  --worker-connections 1000 \
  --timeout 60 \
  app:app
```

**Option 2: Kubernetes**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rag-system
spec:
  replicas: 3
  selector:
    matchLabels:
      app: rag-system
  template:
    metadata:
      labels:
        app: rag-system
    spec:
      containers:
      - name: rag-system
        image: rag-system:latest
        ports:
        - containerPort: 5000
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: api-keys
              key: openai
```

### Vertical Scaling (Bigger Server)

Increase if:
- Concurrent requests > 20
- Latency > 30 seconds
- High CPU utilization (>80%)

Upgrade to:
- More RAM (32GB+)
- Faster CPU (8+ cores)
- Faster storage (NVMe SSD)

---

## API Rate Limiting

### Per-IP Rate Limit
```python
# In config/settings.py
RATE_LIMIT_REQUESTS = 60      # 60 requests
RATE_LIMIT_WINDOW = 60         # per 60 seconds
```

### Implementation with Flask-Limiter
```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["60 per minute"]
)

@app.route("/api/assess", methods=["POST"])
@limiter.limit("10 per minute")
def assess_vulnerability():
    ...
```

---

## Security Hardening

### Enable HTTPS
```bash
# Generate self-signed certificate
openssl req -x509 -newkey rsa:4096 -nodes -out cert.pem -keyout key.pem -days 365

# Run with SSL
python app.py --ssl-certfile=cert.pem --ssl-keyfile=key.pem
```

### Add CORS Headers
```python
from flask_cors import CORS

CORS(app, 
     origins=["https://yourdomain.com"],
     methods=["GET", "POST", "DELETE"],
     allow_headers=["Content-Type"]
)
```

### Implement API Key Authentication
```python
from functools import wraps
from flask import request

def require_api_key(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key')
        if api_key != os.getenv('API_KEY'):
            return {"error": "Unauthorized"}, 401
        return f(*args, **kwargs)
    return decorated_function

@app.route("/api/assess", methods=["POST"])
@require_api_key
def assess_vulnerability():
    ...
```

---

## Troubleshooting

### High Memory Usage
```bash
# Check memory
free -h

# Profile memory
python -m memory_profiler app.py

# Solutions:
# 1. Reduce RETRIEVAL_TOP_K to 10
# 2. Reduce CHUNK_SIZE to 500
# 3. Use Redis caching for frequent queries
```

### Slow API Responses
```bash
# Check response time
curl -w "Total time: %{time_total}s\n" http://localhost:5000/api/stats

# Profile
python -m cProfile app.py

# Identify bottleneck:
# 1. Vector search slow? → Index issue
# 2. LLM call slow? → API latency
# 3. Reranking slow? → Cohere API issue
```

### Vector Search Failures
```bash
# Test vector store
python -c "
from src.vector_store import VectorStore
vs = VectorStore()
stats = vs.get_collection_stats()
print(stats)
"

# Rebuild if corrupted
rm -rf data/vector_db/
python initialize_system.py
```

---

## Maintenance Schedule

### Daily
- [ ] Monitor `logs/rag_system.log`
- [ ] Check error rate
- [ ] Verify API health: `curl /health`

### Weekly
- [ ] Backup vector database
- [ ] Review assessment history
- [ ] Check API usage/costs

### Monthly
- [ ] Update dependencies: `pip list --outdated`
- [ ] Rotate API keys
- [ ] Performance review
- [ ] Security audit

### Quarterly
- [ ] Add new security PDFs
- [ ] Retrain embeddings (if needed)
- [ ] Update system prompts
- [ ] Load testing

---

## Success Criteria for Production

- [ ] **Uptime**: 99.5%+ (1/10,000 requests fail)
- [ ] **Latency**: P95 < 20 seconds, P99 < 30 seconds
- [ ] **Throughput**: 100+ assessments/hour
- [ ] **Cost**: < $1.00 per assessment
- [ ] **Accuracy**: 95%+ hallucination detection
- [ ] **Security**: 0 injection attacks, 0 data leaks
- [ ] **Availability**: 24/7 operation with fallback

---

End of Deployment Guide
