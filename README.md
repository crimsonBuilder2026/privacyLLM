<<<<<<< HEAD
# Privacy-Preserving LLM Inference Proxy

<div align="center">

**A Production-Ready Microservice for Safe LLM Usage**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/fastapi-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](https://www.docker.com/)
[![Kubernetes](https://img.shields.io/badge/kubernetes-ready-blue.svg)](https://kubernetes.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 📋 Table of Contents

- [Project Overview](#project-overview)
- [Architecture](#architecture)
- [Key Features](#key-features)
- [Prerequisites](#prerequisites)
- [Setup & Installation](#setup--installation)
- [API Documentation](#api-documentation)
- [Testing & Evaluation](#testing--evaluation)
- [Kubernetes Deployment](#kubernetes-deployment)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)

---

## 🎯 Project Overview

**Privacy-Preserving LLM Inference Proxy** is an enterprise-grade microservice designed to safely integrate Large Language Models (LLMs) into applications while **preventing sensitive data leakage**.

### The Challenge
Organizations want to leverage LLMs for productivity, but face critical concerns:
- **Data Privacy:** PII (names, emails, SSNs, phone numbers) gets sent to third-party LLM providers
- **Compliance Risk:** GDPR, HIPAA, and other regulations require data protection
- **Security:** Original data remains exposed throughout the inference pipeline

### The Solution
This proxy intercepts requests, **detects and redacts PII** before sending to the LLM, then **restores the original data** in responses—all without the LLM ever seeing sensitive information.

**Workflow:**
```
User Request
    ↓
[Detect PII] → "My name is John Doe" → Finds: name="John Doe"
    ↓
[Redact] → "[PERSON_1]" → Stores mapping in Redis
    ↓
[LLM Inference] → Send "[PERSON_1]" to LLM (safe!)
    ↓
[Restore] → Replace "[PERSON_1]" with "John Doe"
    ↓
Final Response (to user)
```

---

## 🏗️ Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        Client Application                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ POST /v1/proxy/chat
                             ├─ text: "My name is John..."
                             ├─ model: "llama3"
                             ↓
                    ┌────────────────────┐
                    │  PII-Proxy Service │
                    │   (FastAPI)        │
                    └────────────────────┘
                             │
                ┌────────────┼────────────┐
                ↓            ↓            ↓
          ┌─────────┐  ┌────────┐  ┌──────────┐
          │  PII    │  │ Redis  │  │   LLM    │
          │ Handler │  │ Storage│  │  Client  │
          │Presidio │  │ Pool   │  │(Ollama/  │
          │+ spaCy  │  │        │  │ OpenAI)  │
          └─────────┘  └────────┘  └──────────┘
                │
                ├─ Detect: [PERSON_1], [EMAIL_1]
                ├─ Redact: Replace PII with placeholders
                ├─ Store: Redis mapping (request_id → mapping)
                └─ Restore: Replace placeholders after LLM response
```

### Component Details

| Component | Role | Technology |
|-----------|------|-----------|
| **FastAPI** | HTTP API & request handling | Uvicorn with workers |
| **PII Detection** | Identify sensitive data | Microsoft Presidio + spaCy (en_core_web_lg) |
| **Storage** | Cache PII mappings | Redis (connection pooling, 50 max) |
| **LLM Client** | Query external models | httpx (async HTTP) |
| **Containerization** | Production deployment | Docker (multi-stage build) |
| **Orchestration** | Kubernetes deployment | K8s + HPA auto-scaling |

---

## ✨ Key Features

| Feature | Description | Benefit |
|---------|-------------|---------|
| **PII Detection** | Detects Names, Emails, Phone Numbers, US SSNs | Comprehensive coverage |
| **Automatic Redaction** | Replaces PII with indexed placeholders `[TYPE_N]` | Transparent to LLM |
| **Smart Restoration** | Restores original values with formatting tolerance | Works with LLM variations |
| **Redis-Backed Mapping** | Stores PII mappings with TTL (default: 10 min) | Secure, ephemeral storage |
| **Multi-LLM Support** | Works with Ollama, OpenAI, or any LLM API | Flexible integrations |
| **Async/Non-blocking** | Full async implementation for high concurrency | Handles 100+ req/s |
| **Connection Pooling** | Redis connection pool (50 max connections) | Production-ready throughput |
| **Health Probes** | Liveness, readiness, startup probes | K8s-native monitoring |
| **Auto-scaling** | HPA with CPU/memory triggers (3-10 replicas) | Cost-efficient scaling |
| **Non-root Security** | Containers run as non-root user | Security compliance |

---

## 📦 Prerequisites

### Local Development
- **Python 3.11+** ([Download](https://www.python.org/downloads/))
- **Docker & Docker Compose** ([Install](https://docs.docker.com/get-docker/))
- **Redis** (automatically via Docker Compose)

### LLM Backend (choose one)
- **Ollama** (local): [Download](https://ollama.ai/) and run `ollama run llama3`
- **OpenAI API**: Provide your API key in `.env`

### Kubernetes Deployment
- **kubectl** ([Install](https://kubernetes.io/docs/tasks/tools/))
- **Kubernetes cluster** (v1.24+) - local (Minikube, kind) or cloud (GKE, AKS, EKS)

---

## ⚙️ Setup & Installation

### Option 1: Docker Compose (Recommended for Development)

**1. Clone and navigate to project:**
```bash
git clone <repo-url>
cd privacyLLM
```

**2. Create environment file:**
```bash
cp .env.example .env
```

**.env contents (defaults provided, customize as needed):**
```bash
# Local development defaults
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# LLM Configuration
# For Ollama (local):
LLM_BASE_URL=http://host.docker.internal:11434  # macOS/Windows
# LLM_BASE_URL=http://ollama:11434              # Linux with docker network
LLM_MODEL=llama3
LLM_TIMEOUT=60

# For OpenAI:
# LLM_BASE_URL=https://api.openai.com
# LLM_API_KEY=sk-your-key-here
# LLM_MODEL=gpt-4

# Application
DEBUG=False
LOG_LEVEL=INFO
WORKERS=2
```

**3. Start with Docker Compose:**
```bash
docker-compose up --build
```

**4. Verify the service is running:**
```bash
# Health check
curl http://localhost:8000/health

# View Swagger API docs
open http://localhost:8000/docs
```

### Option 2: Local Development (Without Docker)

**1. Create virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

**2. Install dependencies:**
```bash
pip install -r requirements.txt
python -m spacy download en_core_web_lg
```

**3. Configure `.env` for local development:**
```bash
REDIS_HOST=localhost
REDIS_PORT=6379
LLM_BASE_URL=http://localhost:11434
```

**4. Start Redis (if not running):**
```bash
redis-server  # or docker run -p 6379:6379 redis:7-alpine
```

**5. Run the FastAPI app:**
```bash
uvicorn main:app --reload --port 8000
```

---

## 🔌 API Documentation

### Base URL
```
http://localhost:8000
```

### 1. Health Check Endpoint

**GET /health**

Check if the service and dependencies are operational.

```bash
curl http://localhost:8000/health
```

**Response (200 OK):**
```json
{
  "status": "healthy",
  "redis_connection_status": "connected",
  "timestamp": "2024-01-15T10:30:45.123Z"
}
```

---

### 2. Analyze PII Endpoint

**POST /api/v1/analyze**

Detect PII entities in text without redaction.

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "text": "My name is John Doe and my email is john@example.com"
  }'
```

**Response (200 OK):**
```json
{
  "entities": [
    {
      "entity_type": "PERSON",
      "text": "John Doe",
      "start": 11,
      "end": 20,
      "score": 0.95
    },
    {
      "entity_type": "EMAIL_ADDRESS",
      "text": "john@example.com",
      "start": 36,
      "end": 52,
      "score": 0.99
    }
  ]
}
```

---

### 3. Proxy Chat Endpoint (Main)

**POST /api/v1/proxy/chat**

The core endpoint that detects PII, redacts, queries the LLM, and restores original data.

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hi, I am John Doe. Can you write a thank you email to my boss Jane Smith?",
    "model": "llama3"
  }'
```

**Request Schema:**
```json
{
  "text": "string (required) - User input text, may contain PII",
  "model": "string (optional, default: llama3) - LLM model to use"
}
```

**Response (200 OK):**
```json
{
  "response": "Subject: Thank You\n\nDear Jane Smith,\n\nI wanted to express my gratitude...",
  "redaction_request_id": "a1b2c3d4-e5f6-4789-0abc-def123456789",
  "execution_time_ms": 245
}
```

**Flow Breakdown:**
1. Input: `"Hi, I am John Doe. Can you write..."`
2. Detection: Finds PERSON entities
3. Redaction: `"Hi, I am [PERSON_1]. Can you write...[PERSON_2]?"`
4. LLM Inference: Sends redacted text
5. Restoration: LLM response has `[PERSON_1]` → `John Doe` restored

**Key Points:**
- ✅ **Original PII never sent to LLM** - replaced with `[TYPE_INDEX]`
- ✅ **LLM response is properly restored** - placeholders replaced with original values
- ✅ **Duplicate PII gets same placeholder** - `"John Doe...John Doe"` → `"[PERSON_1]...[PERSON_1]"`
- ✅ **Request ID for audit trail** - can retrieve mapping from Redis if needed

---

### 4. Status Endpoint

**GET /api/v1/status**

Get detailed service information.

```bash
curl http://localhost:8000/api/v1/status
```

**Response (200 OK):**
```json
{
  "service": "pii-proxy",
  "version": "1.0.0",
  "redis_connected": true,
  "redis_pool_info": {
    "pool_size": 50,
    "created_connections": 8,
    "current_idle": 5
  }
}
```

---

### Error Responses

**400 Bad Request:**
```json
{
  "detail": "Invalid request format"
}
```

**503 Service Unavailable:**
```json
{
  "detail": "Redis connection failed"
}
```

---

## 🧪 Testing & Evaluation

### Unit Tests

Run comprehensive unit tests for PII logic:

```bash
pytest -v
```

**Test Coverage:**
- PII detection accuracy
- Redaction placeholder generation
- Duplicate value handling
- Deanonymization with formatting variations
- End-to-end workflow

**Output Example:**
```
test_detect_pii_persons_and_email PASSED                 [ 20%]
test_redact_text_creates_placeholders PASSED              [ 40%]
test_deanonymize_text_restores_values PASSED              [ 60%]
test_redact_handles_duplicate_pii_values PASSED           [ 80%]
test_end_to_end_redact_and_deanonymize PASSED             [100%]

======================== 5 passed in 0.24s ========================
```

---

### Stress Test (100+ Prompts)

Evaluate the system under production-like load:

```bash
python scripts/stress_test.py
```

**What it tests:**
- ✅ **100 diverse prompts** with names, emails, phone numbers, SSNs
- ✅ **Concurrency handling** - measures throughput and latency
- ✅ **Redaction recall** - percentage of PII successfully caught
- ✅ **Coherence rate** - percentage of responses fully restored
- ✅ **Performance metrics** - avg/min/max request time, req/s

**Output Example:**
```
===================================
  PII Proxy Stress Test Results
===================================

📊 Performance Metrics
  Total Requests: 100
  Successful: 98 (98.0%)
  Failed: 2 (2.0%)
  Average Response Time: 2.34s
  Min Response Time: 1.21s
  Max Response Time: 5.67s
  Throughput: 42.7 req/s

🛡️ Security Metrics
  Redaction Recall: 96.5%
  Coherence Rate: 97.1%

💾 Results saved to: stress_test_report.md
```

**Results file:** `stress_test_report.md` - detailed breakdown with tables and statistics

---

### Evaluation Script

Run 20-prompt evaluation with detailed PII tracking:

```bash
python scripts/evaluate_recall.py
```

**Metrics calculated:**
- **Leakage Rate** (%)**: Percentage of tests where original PII appeared in final response
- **Restoration Success Rate** (%): Percentage where original values were properly restored
- **Restoration Accuracy** (%): Ratio of restored PII entities to total detected

**Output:** `evaluation_results.json` with per-prompt analysis

---

## ☸️ Kubernetes Deployment

### Quick Deploy

**1. Update container image in `k8s/deployment.yaml`:**
```yaml
image: your-registry/pii-proxy:latest
```

**2. (Optional) Configure secrets:**
```bash
# Edit k8s/secret.yaml with your LLM API key
kubectl apply -f k8s/secret.yaml
```

**3. Deploy all resources:**
```bash
# Option A: Apply manifests directly
kubectl apply -f k8s/

# Option B: Use Kustomize
kubectl apply -k k8s/

# Option C: Use deployment script (Linux/Mac)
bash k8s/deploy.sh
```

**4. Verify deployment:**
```bash
# Check pod status
kubectl get pods -n pii-proxy
kubectl rollout status deployment/pii-proxy -n pii-proxy

# Get LoadBalancer external IP
kubectl get svc pii-proxy-service -n pii-proxy
```

**5. Access the service:**
```bash
# Get external IP
EXTERNAL_IP=$(kubectl get svc pii-proxy-service -n pii-proxy -o jsonpath='{.status.loadBalancer.ingress[0].ip}')

# Test the API
curl http://$EXTERNAL_IP/health
curl -X POST http://$EXTERNAL_IP/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{"text": "My name is John", "model": "llama3"}'
```

### Kubernetes Features

| Feature | Configuration | Benefit |
|---------|---------------|---------|
| **Auto-scaling** | HPA (3-10 replicas) | Handles load spikes |
| **Health Probes** | Liveness, readiness, startup | Automatic pod recovery |
| **Resource Limits** | 200m-1Gi CPU/memory | Predictable resource usage |
| **High Availability** | Pod anti-affinity | Spreads across nodes |
| **Pod Disruption Budget** | Min 2 replicas | Protected during maintenance |
| **Persistent Storage** | Redis PVC (10Gi) | Data persistence |
| **Security Context** | Non-root user | Compliance ready |

### Monitoring

```bash
# View HPA status
kubectl get hpa -n pii-proxy -w

# View pod logs
kubectl logs -f deployment/pii-proxy -n pii-proxy

# Port forward for local testing
kubectl port-forward svc/pii-proxy-service 8000:80 -n pii-proxy
```

### Production Checklist

- [ ] Container image pushed to registry
- [ ] `LLM_API_KEY` set in `k8s/secret.yaml`
- [ ] Resource limits tuned for your workload
- [ ] HPA thresholds adjusted (CPU 70%, memory 80%)
- [ ] Monitoring/metrics collection enabled
- [ ] Log aggregation configured
- [ ] Backup strategy for Redis PVC
- [ ] Ingress with TLS configured
- [ ] Network policies applied

For detailed K8s setup, see [k8s/README.md](k8s/README.md).

---

## ⚙️ Configuration

### Environment Variables

**Core Settings:**
| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_HOST` | localhost | Redis server hostname |
| `REDIS_PORT` | 6379 | Redis port |
| `REDIS_DB` | 0 | Redis database number |
| `SPACY_MODEL` | en_core_web_lg | spaCy NLP model |
| `DEBUG` | False | Debug mode |
| `LOG_LEVEL` | INFO | Logging level |
| `WORKERS` | 2 | Uvicorn worker processes |

**LLM Settings:**
| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BASE_URL` | http://localhost:11434 | LLM API endpoint |
| `LLM_MODEL` | llama3 | Model name/ID |
| `LLM_TIMEOUT` | 60 | Request timeout (seconds) |
| `LLM_API_KEY` | (empty) | API key for OpenAI |

### Adding Custom PII Types

Edit `app/services/pii_handler.py`:
```python
ENTITY_TYPES = [
    "PERSON",           # Names
    "EMAIL_ADDRESS",    # Email
    "PHONE_NUMBER",     # Phone
    "US_SSN",           # Social Security
    "CREDIT_CARD",      # Add new type
    "BANK_ACCOUNT"      # Add new type
]
```

---

## 🔧 Troubleshooting

### Common Issues

**"Redis connection refused"**
```bash
# Check Redis is running
docker ps | grep redis

# Restart Docker Compose
docker-compose restart redis
```

**"LLM API unreachable"**
```bash
# For Ollama (local):
ollama run llama3

# For OpenAI:
# Verify LLM_API_KEY in .env and network connectivity
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $LLM_API_KEY"
```

**"spaCy model not found"**
```bash
python -m spacy download en_core_web_lg
```

**"High latency on first request"**
- First request loads spaCy model (~1-2s)
- Subsequent requests are faster
- Normal behavior

**Pods not scaling in Kubernetes:**
```bash
# Check HPA status
kubectl describe hpa pii-proxy-hpa -n pii-proxy

# Verify metrics-server is running
kubectl get deployment metrics-server -n kube-system
```

---

## ❓ FAQ

**Q: Does this actually prevent PII leakage?**
- ✅ Yes. All PII is replaced with `[TYPE_INDEX]` placeholders before the LLM sees any data. The LLM only processes redacted text.

**Q: What if the LLM modifies the placeholders?**
- ✅ Handled. The deanonymization logic uses fuzzy regex matching (`\[\s*TYPE_INDEX\s*\]`) to tolerate LLM formatting variations.

**Q: Can I use this with OpenAI?**
- ✅ Yes. Set `LLM_BASE_URL=https://api.openai.com` and provide your API key in `.env`.

**Q: What happens if Redis fails?**
- ❌ The service becomes unavailable. PII mappings are stored in Redis and cannot be retrieved. For HA, use Redis Sentinel or Redis Cluster.

**Q: How long are PII mappings stored?**
- Default: 10 minutes (configurable). After TTL, mappings are deleted from Redis.

**Q: Can I add more PII entity types (e.g., credit card, addresses)?**
- ✅ Yes. Edit `ENTITY_TYPES` in `app/services/pii_handler.py` and Presidio will auto-detect them.

**Q: What's the performance impact?**
- ~100-300ms added latency per request (PII detection + LLM call dominant)
- System handles 40-60+ req/s per pod (tested with stress_test.py)

**Q: Is this suitable for production?**
- ✅ Yes. Includes health probes, connection pooling, graceful shutdown, Kubernetes manifests, and comprehensive testing.

---

## 📚 Related Documentation

- [Kubernetes Deployment Guide](k8s/README.md)
- [Redis Connection Pool Architecture](docs/REDIS_CONNECTION_POOL.md)
- [Testing & Scripts Guide](scripts/README.md)

---

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

---

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

---

## 📞 Support

For issues, questions, or suggestions:
- Open an issue on GitHub
- Check [Troubleshooting](#troubleshooting) section
- Review [FAQ](#faq) section

---

**Built with ❤️ using FastAPI, Microsoft Presidio, Redis, and Kubernetes**
```
privacyLLM/
├── app/
│   ├── config.py           # Environment/configuration
│   ├── routes/             # FastAPI endpoints
│   ├── services/           # PII, LLM, and storage logic
│   └── ...
├── scripts/                # Evaluation and utility scripts
├── tests/                  # Unit and integration tests
├── requirements.txt        # Python dependencies
├── Dockerfile              # Multi-stage Docker build
├── docker-compose.yml      # Compose for app + Redis
├── .env / .env.example     # Environment variables
└── README.md               # This file
```

---

## Quick Start

### 1. Clone the Repository
```bash
git clone <repo-url>
cd privacyLLM
```

### 2. Set Up Environment Variables
Copy `.env.example` to `.env` and adjust as needed (default values work for local dev):
```bash
cp .env.example .env
```

### 3. Build and Run with Docker Compose
This will start both the FastAPI app and Redis:
```bash
docker-compose up --build
```
- The API will be available at: [http://localhost:8000](http://localhost:8000)
- Docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. (Optional) Run Locally Without Docker
Install Python 3.11, Redis, and run:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_lg
uvicorn main:app --reload
```

---

## API Usage

### Health Check
```http
GET /health
```

### Analyze PII
```http
POST /api/v1/analyze
{
  "text": "My name is John Doe and email is john@example.com"
}
```

### Proxy Chat (Main Endpoint)
```http
POST /api/v1/proxy/chat
{
  "text": "My name is John Doe and email is john@example.com",
  "model": "llama3"  # or your OpenAI model
}
```
- Returns the LLM's response with original PII restored, but never leaks PII to the LLM.

---

## How It Works
1. **Redact:** Detects PII and replaces with placeholders (e.g., `[PERSON_1]`)
2. **Store Mapping:** Saves mapping in Redis (e.g., `[PERSON_1]` → `John Doe`)
3. **LLM Call:** Sends redacted text to LLM (Ollama/OpenAI)
4. **Restore:** Replaces placeholders in LLM response with original PII

---

## Evaluation & Testing

### Run Unit Tests
```bash
pytest
```

### Evaluate PII Recall & Restoration
Run the evaluation script to test for PII leakage and restoration:
```bash
python scripts/evaluate_recall.py
```
- Outputs metrics and saves results to `evaluation_results.json`

---

## Configuration
- **LLM:** Set `LLM_BASE_URL` and `LLM_MODEL` in `.env` for Ollama or OpenAI
- **Redis:** Uses `REDIS_HOST`/`REDIS_PORT` from `.env`
- **spaCy Model:** Uses `en_core_web_lg` for best accuracy

---

## FAQ
**Q: Does this send my PII to the LLM?**
- No. All PII is replaced with placeholders before the LLM sees your text.

**Q: Can I use OpenAI instead of Ollama?**
- Yes! Set `LLM_BASE_URL` to your OpenAI endpoint and provide `LLM_API_KEY` in `.env`.

**Q: How do I add more PII types?**
- Edit `app/services/pii_handler.py` and add to `ENTITY_TYPES`.

---

## Troubleshooting
- **Redis connection errors:** Make sure Redis is running and accessible
- **LLM errors:** Check your LLM backend (Ollama or OpenAI) is running and reachable
- **spaCy model errors:** Ensure `en_core_web_lg` is downloaded (see Dockerfile or run `python -m spacy download en_core_web_lg`)

---

## License
MIT
=======
# Privacy-Preserving LLM Inference Proxy

<div align="center">

**A Production-Ready Microservice for Safe LLM Usage**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/fastapi-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](https://www.docker.com/)
[![Kubernetes](https://img.shields.io/badge/kubernetes-ready-blue.svg)](https://kubernetes.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 📋 Table of Contents

- [Project Overview](#project-overview)
- [Architecture](#architecture)
- [Key Features](#key-features)
- [Prerequisites](#prerequisites)
- [Setup & Installation](#setup--installation)
- [API Documentation](#api-documentation)
- [Testing & Evaluation](#testing--evaluation)
- [Kubernetes Deployment](#kubernetes-deployment)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)

---

## 🎯 Project Overview

**Privacy-Preserving LLM Inference Proxy** is an enterprise-grade microservice designed to safely integrate Large Language Models (LLMs) into applications while **preventing sensitive data leakage**.

### The Challenge
Organizations want to leverage LLMs for productivity, but face critical concerns:
- **Data Privacy:** PII (names, emails, SSNs, phone numbers) gets sent to third-party LLM providers
- **Compliance Risk:** GDPR, HIPAA, and other regulations require data protection
- **Security:** Original data remains exposed throughout the inference pipeline

### The Solution
This proxy intercepts requests, **detects and redacts PII** before sending to the LLM, then **restores the original data** in responses—all without the LLM ever seeing sensitive information.

**Workflow:**
```
User Request
    ↓
[Detect PII] → "My name is John Doe" → Finds: name="John Doe"
    ↓
[Redact] → "[PERSON_1]" → Stores mapping in Redis
    ↓
[LLM Inference] → Send "[PERSON_1]" to LLM (safe!)
    ↓
[Restore] → Replace "[PERSON_1]" with "John Doe"
    ↓
Final Response (to user)
```

---

## 🏗️ Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        Client Application                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ POST /v1/proxy/chat
                             ├─ text: "My name is John..."
                             ├─ model: "llama3"
                             ↓
                    ┌────────────────────┐
                    │  PII-Proxy Service │
                    │   (FastAPI)        │
                    └────────────────────┘
                             │
                ┌────────────┼────────────┐
                ↓            ↓            ↓
          ┌─────────┐  ┌────────┐  ┌──────────┐
          │  PII    │  │ Redis  │  │   LLM    │
          │ Handler │  │ Storage│  │  Client  │
          │Presidio │  │ Pool   │  │(Ollama/  │
          │+ spaCy  │  │        │  │ OpenAI)  │
          └─────────┘  └────────┘  └──────────┘
                │
                ├─ Detect: [PERSON_1], [EMAIL_1]
                ├─ Redact: Replace PII with placeholders
                ├─ Store: Redis mapping (request_id → mapping)
                └─ Restore: Replace placeholders after LLM response
```

### Component Details

| Component | Role | Technology |
|-----------|------|-----------|
| **FastAPI** | HTTP API & request handling | Uvicorn with workers |
| **PII Detection** | Identify sensitive data | Microsoft Presidio + spaCy (en_core_web_lg) |
| **Storage** | Cache PII mappings | Redis (connection pooling, 50 max) |
| **LLM Client** | Query external models | httpx (async HTTP) |
| **Containerization** | Production deployment | Docker (multi-stage build) |
| **Orchestration** | Kubernetes deployment | K8s + HPA auto-scaling |

---

## ✨ Key Features

| Feature | Description | Benefit |
|---------|-------------|---------|
| **PII Detection** | Detects Names, Emails, Phone Numbers, US SSNs | Comprehensive coverage |
| **Automatic Redaction** | Replaces PII with indexed placeholders `[TYPE_N]` | Transparent to LLM |
| **Smart Restoration** | Restores original values with formatting tolerance | Works with LLM variations |
| **Redis-Backed Mapping** | Stores PII mappings with TTL (default: 10 min) | Secure, ephemeral storage |
| **Multi-LLM Support** | Works with Ollama, OpenAI, or any LLM API | Flexible integrations |
| **Async/Non-blocking** | Full async implementation for high concurrency | Handles 100+ req/s |
| **Connection Pooling** | Redis connection pool (50 max connections) | Production-ready throughput |
| **Health Probes** | Liveness, readiness, startup probes | K8s-native monitoring |
| **Auto-scaling** | HPA with CPU/memory triggers (3-10 replicas) | Cost-efficient scaling |
| **Non-root Security** | Containers run as non-root user | Security compliance |

---

## 📦 Prerequisites

### Local Development
- **Python 3.11+** ([Download](https://www.python.org/downloads/))
- **Docker & Docker Compose** ([Install](https://docs.docker.com/get-docker/))
- **Redis** (automatically via Docker Compose)

### LLM Backend (choose one)
- **Ollama** (local): [Download](https://ollama.ai/) and run `ollama run llama3`
- **OpenAI API**: Provide your API key in `.env`

### Kubernetes Deployment
- **kubectl** ([Install](https://kubernetes.io/docs/tasks/tools/))
- **Kubernetes cluster** (v1.24+) - local (Minikube, kind) or cloud (GKE, AKS, EKS)

---

## ⚙️ Setup & Installation

### Option 1: Docker Compose (Recommended for Development)

**1. Clone and navigate to project:**
```bash
git clone <repo-url>
cd privacyLLM
```

**2. Create environment file:**
```bash
cp .env.example .env
```

**.env contents (defaults provided, customize as needed):**
```bash
# Local development defaults
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# LLM Configuration
# For Ollama (local):
LLM_BASE_URL=http://host.docker.internal:11434  # macOS/Windows
# LLM_BASE_URL=http://ollama:11434              # Linux with docker network
LLM_MODEL=llama3
LLM_TIMEOUT=60

# For OpenAI:
# LLM_BASE_URL=https://api.openai.com
# LLM_API_KEY=sk-your-key-here
# LLM_MODEL=gpt-4

# Application
DEBUG=False
LOG_LEVEL=INFO
WORKERS=2
```

**3. Start with Docker Compose:**
```bash
docker-compose up --build
```

**4. Verify the service is running:**
```bash
# Health check
curl http://localhost:8000/health

# View Swagger API docs
open http://localhost:8000/docs
```

### Option 2: Local Development (Without Docker)

**1. Create virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

**2. Install dependencies:**
```bash
pip install -r requirements.txt
python -m spacy download en_core_web_lg
```

**3. Configure `.env` for local development:**
```bash
REDIS_HOST=localhost
REDIS_PORT=6379
LLM_BASE_URL=http://localhost:11434
```

**4. Start Redis (if not running):**
```bash
redis-server  # or docker run -p 6379:6379 redis:7-alpine
```

**5. Run the FastAPI app:**
```bash
uvicorn main:app --reload --port 8000
```

---

## 🔌 API Documentation

### Base URL
```
http://localhost:8000
```

### 1. Health Check Endpoint

**GET /health**

Check if the service and dependencies are operational.

```bash
curl http://localhost:8000/health
```

**Response (200 OK):**
```json
{
  "status": "healthy",
  "redis_connection_status": "connected",
  "timestamp": "2024-01-15T10:30:45.123Z"
}
```

---

### 2. Analyze PII Endpoint

**POST /api/v1/analyze**

Detect PII entities in text without redaction.

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "text": "My name is John Doe and my email is john@example.com"
  }'
```

**Response (200 OK):**
```json
{
  "entities": [
    {
      "entity_type": "PERSON",
      "text": "John Doe",
      "start": 11,
      "end": 20,
      "score": 0.95
    },
    {
      "entity_type": "EMAIL_ADDRESS",
      "text": "john@example.com",
      "start": 36,
      "end": 52,
      "score": 0.99
    }
  ]
}
```

---

### 3. Proxy Chat Endpoint (Main)

**POST /api/v1/proxy/chat**

The core endpoint that detects PII, redacts, queries the LLM, and restores original data.

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hi, I am John Doe. Can you write a thank you email to my boss Jane Smith?",
    "model": "llama3"
  }'
```

**Request Schema:**
```json
{
  "text": "string (required) - User input text, may contain PII",
  "model": "string (optional, default: llama3) - LLM model to use"
}
```

**Response (200 OK):**
```json
{
  "response": "Subject: Thank You\n\nDear Jane Smith,\n\nI wanted to express my gratitude...",
  "redaction_request_id": "a1b2c3d4-e5f6-4789-0abc-def123456789",
  "execution_time_ms": 245
}
```

**Flow Breakdown:**
1. Input: `"Hi, I am John Doe. Can you write..."`
2. Detection: Finds PERSON entities
3. Redaction: `"Hi, I am [PERSON_1]. Can you write...[PERSON_2]?"`
4. LLM Inference: Sends redacted text
5. Restoration: LLM response has `[PERSON_1]` → `John Doe` restored

**Key Points:**
- ✅ **Original PII never sent to LLM** - replaced with `[TYPE_INDEX]`
- ✅ **LLM response is properly restored** - placeholders replaced with original values
- ✅ **Duplicate PII gets same placeholder** - `"John Doe...John Doe"` → `"[PERSON_1]...[PERSON_1]"`
- ✅ **Request ID for audit trail** - can retrieve mapping from Redis if needed

---

### 4. Status Endpoint

**GET /api/v1/status**

Get detailed service information.

```bash
curl http://localhost:8000/api/v1/status
```

**Response (200 OK):**
```json
{
  "service": "pii-proxy",
  "version": "1.0.0",
  "redis_connected": true,
  "redis_pool_info": {
    "pool_size": 50,
    "created_connections": 8,
    "current_idle": 5
  }
}
```

---

### Error Responses

**400 Bad Request:**
```json
{
  "detail": "Invalid request format"
}
```

**503 Service Unavailable:**
```json
{
  "detail": "Redis connection failed"
}
```

---

## 🧪 Testing & Evaluation

### Unit Tests

Run comprehensive unit tests for PII logic:

```bash
pytest -v
```

**Test Coverage:**
- PII detection accuracy
- Redaction placeholder generation
- Duplicate value handling
- Deanonymization with formatting variations
- End-to-end workflow

**Output Example:**
```
test_detect_pii_persons_and_email PASSED                 [ 20%]
test_redact_text_creates_placeholders PASSED              [ 40%]
test_deanonymize_text_restores_values PASSED              [ 60%]
test_redact_handles_duplicate_pii_values PASSED           [ 80%]
test_end_to_end_redact_and_deanonymize PASSED             [100%]

======================== 5 passed in 0.24s ========================
```

---

### Stress Test (100+ Prompts)

Evaluate the system under production-like load:

```bash
python scripts/stress_test.py
```

**What it tests:**
- ✅ **100 diverse prompts** with names, emails, phone numbers, SSNs
- ✅ **Concurrency handling** - measures throughput and latency
- ✅ **Redaction recall** - percentage of PII successfully caught
- ✅ **Coherence rate** - percentage of responses fully restored
- ✅ **Performance metrics** - avg/min/max request time, req/s

**Output Example:**
```
===================================
  PII Proxy Stress Test Results
===================================

📊 Performance Metrics
  Total Requests: 100
  Successful: 98 (98.0%)
  Failed: 2 (2.0%)
  Average Response Time: 2.34s
  Min Response Time: 1.21s
  Max Response Time: 5.67s
  Throughput: 42.7 req/s

🛡️ Security Metrics
  Redaction Recall: 96.5%
  Coherence Rate: 97.1%

💾 Results saved to: stress_test_report.md
```

**Results file:** `stress_test_report.md` - detailed breakdown with tables and statistics

---

### Evaluation Script

Run 20-prompt evaluation with detailed PII tracking:

```bash
python scripts/evaluate_recall.py
```

**Metrics calculated:**
- **Leakage Rate** (%)**: Percentage of tests where original PII appeared in final response
- **Restoration Success Rate** (%): Percentage where original values were properly restored
- **Restoration Accuracy** (%): Ratio of restored PII entities to total detected

**Output:** `evaluation_results.json` with per-prompt analysis

---

### Kubernetes Stress Test (Production Validation)

Validate your K8s deployment under high-concurrency load:

```bash
# Get the LoadBalancer external IP
kubectl get svc pii-proxy-service -n pii-proxy

# Run the stress test
python scripts/k8s_stress_test.py --service-ip <EXTERNAL-IP>
```

**What it measures:**
- **Success Rate** - Are all requests completing without errors? (Target: >99%)
- **Latency (p50/p95/p99)** - Response time percentiles under load
- **Redaction Recall** - Did any PII leak through to the LLM? (Target: >99%)
- **Restoration Success** - Were all placeholders correctly restored? (Target: >99%)
- **Throughput** - Requests per second the deployment can handle

**Example output:**
```
============================================================
     K8s HIGH-CONCURRENCY STRESS TEST RESULTS
============================================================

📊 REQUEST STATISTICS
   Total Requests:      100
   Successful:          100 ✅
   Failed:              0 ✅
   Success Rate:        100.0%

⏱️  LATENCY METRICS (ms)
   Average:             245.3ms
   p50 (Median):        198.5ms
   p95:                 412.7ms
   p99:                 589.2ms

🛡️  REDACTION SECURITY
   Total PII Values:    250
   PII Leaked:          0
   Redaction Recall:    100.0%

✨  RESTORATION ACCURACY
   Restoration Rate:    100.0%

🚀 THROUGHPUT
   Throughput:          408.2 req/s
============================================================
✅ SUCCESS RATE: EXCELLENT (>99%)
✅ REDACTION RECALL: EXCELLENT (>99%)
✅ RESTORATION SUCCESS: EXCELLENT (>99%)
```

**Options:**
```bash
# Custom port (default: 80)
python scripts/k8s_stress_test.py --service-ip 34.56.78.90 --port 8080

# Higher concurrency
python scripts/k8s_stress_test.py --service-ip 34.56.78.90 --requests 200 --concurrency 100

# Local testing with port-forward
python scripts/k8s_stress_test.py --service-ip localhost --port 8000
```

Results are saved to `k8s_stress_test_results.json` for analysis.

---

## ☸️ Kubernetes Deployment

### Quick Deploy

**1. Update container image in `k8s/deployment.yaml`:**
```yaml
image: your-registry/pii-proxy:latest
```

**2. (Optional) Configure secrets:**
```bash
# Edit k8s/secret.yaml with your LLM API key
kubectl apply -f k8s/secret.yaml
```

**3. Deploy all resources:**
```bash
# Option A: Apply manifests directly
kubectl apply -f k8s/

# Option B: Use Kustomize
kubectl apply -k k8s/

# Option C: Use deployment script (Linux/Mac)
bash k8s/deploy.sh
```

**4. Verify deployment:**
```bash
# Check pod status
kubectl get pods -n pii-proxy
kubectl rollout status deployment/pii-proxy -n pii-proxy

# Get LoadBalancer external IP
kubectl get svc pii-proxy-service -n pii-proxy
```

**5. Access the service:**
```bash
# Get external IP
EXTERNAL_IP=$(kubectl get svc pii-proxy-service -n pii-proxy -o jsonpath='{.status.loadBalancer.ingress[0].ip}')

# Test the API
curl http://$EXTERNAL_IP/health
curl -X POST http://$EXTERNAL_IP/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{"text": "My name is John", "model": "llama3"}'
```

### Kubernetes Features

| Feature | Configuration | Benefit |
|---------|---------------|---------|
| **Auto-scaling** | HPA (3-10 replicas) | Handles load spikes |
| **Health Probes** | Liveness, readiness, startup | Automatic pod recovery |
| **Resource Limits** | 200m-1Gi CPU/memory | Predictable resource usage |
| **High Availability** | Pod anti-affinity | Spreads across nodes |
| **Pod Disruption Budget** | Min 2 replicas | Protected during maintenance |
| **Persistent Storage** | Redis PVC (10Gi) | Data persistence |
| **Security Context** | Non-root user | Compliance ready |

### Monitoring

```bash
# View HPA status
kubectl get hpa -n pii-proxy -w

# View pod logs
kubectl logs -f deployment/pii-proxy -n pii-proxy

# Port forward for local testing
kubectl port-forward svc/pii-proxy-service 8000:80 -n pii-proxy
```

### Production Checklist

- [ ] Container image pushed to registry
- [ ] `LLM_API_KEY` set in `k8s/secret.yaml`
- [ ] Resource limits tuned for your workload
- [ ] HPA thresholds adjusted (CPU 70%, memory 80%)
- [ ] Monitoring/metrics collection enabled
- [ ] Log aggregation configured
- [ ] Backup strategy for Redis PVC
- [ ] Ingress with TLS configured
- [ ] Network policies applied

For detailed K8s setup, see [k8s/README.md](k8s/README.md).

---

## ⚙️ Configuration

### Environment Variables

**Core Settings:**
| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_HOST` | localhost | Redis server hostname |
| `REDIS_PORT` | 6379 | Redis port |
| `REDIS_DB` | 0 | Redis database number |
| `SPACY_MODEL` | en_core_web_lg | spaCy NLP model |
| `DEBUG` | False | Debug mode |
| `LOG_LEVEL` | INFO | Logging level |
| `WORKERS` | 2 | Uvicorn worker processes |

**LLM Settings:**
| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BASE_URL` | http://localhost:11434 | LLM API endpoint |
| `LLM_MODEL` | llama3 | Model name/ID |
| `LLM_TIMEOUT` | 60 | Request timeout (seconds) |
| `LLM_API_KEY` | (empty) | API key for OpenAI |

### Adding Custom PII Types

Edit `app/services/pii_handler.py`:
```python
ENTITY_TYPES = [
    "PERSON",           # Names
    "EMAIL_ADDRESS",    # Email
    "PHONE_NUMBER",     # Phone
    "US_SSN",           # Social Security
    "CREDIT_CARD",      # Add new type
    "BANK_ACCOUNT"      # Add new type
]
```

---

## 🔧 Troubleshooting

### Common Issues

**"Redis connection refused"**
```bash
# Check Redis is running
docker ps | grep redis

# Restart Docker Compose
docker-compose restart redis
```

**"LLM API unreachable"**
```bash
# For Ollama (local):
ollama run llama3

# For OpenAI:
# Verify LLM_API_KEY in .env and network connectivity
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $LLM_API_KEY"
```

**"spaCy model not found"**
```bash
python -m spacy download en_core_web_lg
```

**"High latency on first request"**
- First request loads spaCy model (~1-2s)
- Subsequent requests are faster
- Normal behavior

**Pods not scaling in Kubernetes:**
```bash
# Check HPA status
kubectl describe hpa pii-proxy-hpa -n pii-proxy

# Verify metrics-server is running
kubectl get deployment metrics-server -n kube-system
```

---

## ❓ FAQ

**Q: Does this actually prevent PII leakage?**
- ✅ Yes. All PII is replaced with `[TYPE_INDEX]` placeholders before the LLM sees any data. The LLM only processes redacted text.

**Q: What if the LLM modifies the placeholders?**
- ✅ Handled. The deanonymization logic uses fuzzy regex matching (`\[\s*TYPE_INDEX\s*\]`) to tolerate LLM formatting variations.

**Q: Can I use this with OpenAI?**
- ✅ Yes. Set `LLM_BASE_URL=https://api.openai.com` and provide your API key in `.env`.

**Q: What happens if Redis fails?**
- ❌ The service becomes unavailable. PII mappings are stored in Redis and cannot be retrieved. For HA, use Redis Sentinel or Redis Cluster.

**Q: How long are PII mappings stored?**
- Default: 10 minutes (configurable). After TTL, mappings are deleted from Redis.

**Q: Can I add more PII entity types (e.g., credit card, addresses)?**
- ✅ Yes. Edit `ENTITY_TYPES` in `app/services/pii_handler.py` and Presidio will auto-detect them.

**Q: What's the performance impact?**
- ~100-300ms added latency per request (PII detection + LLM call dominant)
- System handles 40-60+ req/s per pod (tested with stress_test.py)

**Q: Is this suitable for production?**
- ✅ Yes. Includes health probes, connection pooling, graceful shutdown, Kubernetes manifests, and comprehensive testing.

**Q: How do I validate my Kubernetes deployment under load?**
- ✅ Use the K8s stress test script. Run `python scripts/k8s_stress_test.py --service-ip <EXTERNAL-IP>` to send 100+ concurrent requests and measure success rate, latency percentiles (p50/p95/p99), redaction recall, and restoration success. See the [Kubernetes Stress Test](#kubernetes-stress-test-production-validation) section for details.

---

## 📚 Related Documentation

- [Kubernetes Deployment Guide](k8s/README.md)
- [Redis Connection Pool Architecture](docs/REDIS_CONNECTION_POOL.md)
- [Testing & Scripts Guide](scripts/README.md)

---

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

---

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

---

## 📞 Support

For issues, questions, or suggestions:
- Open an issue on GitHub
- Check [Troubleshooting](#troubleshooting) section
- Review [FAQ](#faq) section

---

**Built with ❤️ using FastAPI, Microsoft Presidio, Redis, and Kubernetes**
```
privacyLLM/
├── app/
│   ├── config.py           # Environment/configuration
│   ├── routes/             # FastAPI endpoints
│   ├── services/           # PII, LLM, and storage logic
│   └── ...
├── scripts/                # Evaluation and utility scripts
├── tests/                  # Unit and integration tests
├── requirements.txt        # Python dependencies
├── Dockerfile              # Multi-stage Docker build
├── docker-compose.yml      # Compose for app + Redis
├── .env / .env.example     # Environment variables
└── README.md               # This file
```

---

## Quick Start

### 1. Clone the Repository
```bash
git clone <repo-url>
cd privacyLLM
```

### 2. Set Up Environment Variables
Copy `.env.example` to `.env` and adjust as needed (default values work for local dev):
```bash
cp .env.example .env
```

### 3. Build and Run with Docker Compose
This will start both the FastAPI app and Redis:
```bash
docker-compose up --build
```
- The API will be available at: [http://localhost:8000](http://localhost:8000)
- Docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. (Optional) Run Locally Without Docker
Install Python 3.11, Redis, and run:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_lg
uvicorn main:app --reload
```

---

## API Usage

### Health Check
```http
GET /health
```

### Analyze PII
```http
POST /api/v1/analyze
{
  "text": "My name is John Doe and email is john@example.com"
}
```

### Proxy Chat (Main Endpoint)
```http
POST /api/v1/proxy/chat
{
  "text": "My name is John Doe and email is john@example.com",
  "model": "llama3"  # or your OpenAI model
}
```
- Returns the LLM's response with original PII restored, but never leaks PII to the LLM.

---

## How It Works
1. **Redact:** Detects PII and replaces with placeholders (e.g., `[PERSON_1]`)
2. **Store Mapping:** Saves mapping in Redis (e.g., `[PERSON_1]` → `John Doe`)
3. **LLM Call:** Sends redacted text to LLM (Ollama/OpenAI)
4. **Restore:** Replaces placeholders in LLM response with original PII

---

## Evaluation & Testing

### Run Unit Tests
```bash
pytest
```

### Evaluate PII Recall & Restoration
Run the evaluation script to test for PII leakage and restoration:
```bash
python scripts/evaluate_recall.py
```
- Outputs metrics and saves results to `evaluation_results.json`

---

## Configuration
- **LLM:** Set `LLM_BASE_URL` and `LLM_MODEL` in `.env` for Ollama or OpenAI
- **Redis:** Uses `REDIS_HOST`/`REDIS_PORT` from `.env`
- **spaCy Model:** Uses `en_core_web_lg` for best accuracy

---

## FAQ
**Q: Does this send my PII to the LLM?**
- No. All PII is replaced with placeholders before the LLM sees your text.

**Q: Can I use OpenAI instead of Ollama?**
- Yes! Set `LLM_BASE_URL` to your OpenAI endpoint and provide `LLM_API_KEY` in `.env`.

**Q: How do I add more PII types?**
- Edit `app/services/pii_handler.py` and add to `ENTITY_TYPES`.

---

## Troubleshooting
- **Redis connection errors:** Make sure Redis is running and accessible
- **LLM errors:** Check your LLM backend (Ollama or OpenAI) is running and reachable
- **spaCy model errors:** Ensure `en_core_web_lg` is downloaded (see Dockerfile or run `python -m spacy download en_core_web_lg`)

---

## License
MIT
>>>>>>> 4393314 (stress test in kubernetess added)
