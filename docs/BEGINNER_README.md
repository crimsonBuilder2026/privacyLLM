<<<<<<< HEAD
# Beginner's Guide to Privacy-Preserving LLM Proxy

Welcome! This guide will help you understand and run the PII Proxy project in all three ways: **locally, with Docker, or on Kubernetes**. No prior experience needed! 🚀

---

## 📚 Table of Contents

1. [What is This Project?](#what-is-this-project)
2. [How Does It Work? (Simple Explanation)](#how-does-it-work-simple-explanation)
3. [System Architecture Overview](#system-architecture-overview)
4. [Running the Project](#running-the-project)
   - [Option 1: Local Machine (Simplest)](#option-1-local-machine-simplest)
   - [Option 2: Docker (Recommended)](#option-2-docker-recommended)
   - [Option 3: Kubernetes (Production)](#option-3-kubernetes-production)
5. [Understanding Scaling](#understanding-scaling)
6. [System-Level Features Explained](#system-level-features-explained)
7. [Beginner Troubleshooting](#beginner-troubleshooting)

---

## 🤔 What is This Project?

Imagine you're using ChatGPT and you ask it: **"My name is John Smith, can you write a thank you email?"**

### The Problem 😟
- ChatGPT sees your real name "John Smith"
- That data gets sent to OpenAI's servers
- Your boss Jane might also see it if you paste the response
- **Your private information is exposed!**

### The Solution 🛡️
This project is like a **security guard** between you and ChatGPT:

1. **Detects** your private info: "John Smith" → ⚠️ Private name found!
2. **Replaces** it with a code: "John Smith" → `[PERSON_1]`
3. **Sends safe version** to ChatGPT: `[PERSON_1], can you write a thank you email?`
4. **Gets response** from ChatGPT with the code still in it
5. **Restores** your name: `[PERSON_1]` → "John Smith"
6. **Gives you the final result** safely!

```
You: "My name is John Smith..."
     ↓
[Security Guard detects "John Smith"]
     ↓
ChatGPT sees: "[PERSON_1]..."
     ↓
ChatGPT responds: "Dear [PERSON_1], thank you..."
     ↓
[Security Guard restores "John Smith"]
     ↓
You get: "Dear John Smith, thank you..."
```

---

## 🔄 How Does It Work? (Simple Explanation)

### The 4 Steps

#### Step 1: **Detection** 🔍
The system reads your text and looks for sensitive information:
- **Names:** "John Doe", "Jane Smith"
- **Emails:** "john@company.com"
- **Phone numbers:** "+1-555-123-4567"
- **Social Security Numbers:** "123-45-6789"

**Think of it like:** A spell-checker that spots private info instead of typos.

#### Step 2: **Redaction** 🔒
Private info is replaced with numbered placeholders:
```
BEFORE: "Contact my boss Jane at jane@company.com"
AFTER:  "Contact my boss [PERSON_1] at [EMAIL_1]"
```

**The mapping is saved** (in Redis):
```
[PERSON_1] = Jane
[EMAIL_1] = jane@company.com
```

#### Step 3: **LLM Query** 💬
The safe version goes to ChatGPT/Ollama:
```
INPUT:  "Contact my boss [PERSON_1] at [EMAIL_1]"
OUTPUT: "You can email [PERSON_1] at [EMAIL_1] to reach your boss"
```

**ChatGPT never sees the real names!**

#### Step 4: **Restoration** ✨
Placeholders are replaced with real values:
```
LLM RESPONSE: "You can email [PERSON_1] at [EMAIL_1]..."
FINAL OUTPUT: "You can email Jane at jane@company.com..."
```

---

## 🏗️ System Architecture Overview

### What Are the Moving Parts?

Think of the system like a **restaurant kitchen**:

```
┌──────────────┐
│    You       │  ← Customer (places order)
└──────┬───────┘
       │ "Help me write an email"
       ↓
┌──────────────────┐
│  FastAPI Server  │  ← Front desk (takes your order)
│  (Security      │    Detects: "John" → Needs redacting!
│   Guard)         │
└──────┬───────────┘
       │ 
    ┌──┴──┐ ┌──────────┐
    ↓     ↓ ↓          ↓
   PII   REDIS      LLM
  Handler Storage  (ChatGPT)
    ↓     ↓ ↓          ↓
    └──┬──┘ └──────────┘
       │
       ↓
    Final Response
    (Safe with
     real names!)
```

### The Three Core Components

| Component | What It Does | Restaurant Analogy |
|-----------|-------------|---------------------|
| **FastAPI Server** | Receives requests, coordinates everything | Front desk - takes orders |
| **PII Handler** | Detects and redacts private info | Kitchen prep - cleans ingredients |
| **Redis Storage** | Remembers what we redacted and restores it | Pantry - stores ingredients for later |
| **LLM Client** | Sends safe text to ChatGPT, gets response | Actual cooking |

---

## 🚀 Running the Project

### Option 1: Local Machine (Simplest)

**Best for:** Learning, testing, development

#### Prerequisites Check
```bash
# Check if Python is installed
python --version
# Should show: Python 3.11 or higher

# Check if pip (package manager) is installed
pip --version

# Check if Redis is available
redis-server --version
# OR use Docker: docker run -p 6379:6379 redis:7-alpine
```

#### Step 1: Create Virtual Environment

**What is a virtual environment?** 🐍
Think of it like a separate Python workspace for this project, so it doesn't mess with your other projects.

```bash
# Create the virtual environment
python -m venv venv

# Activate it
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# You should see (venv) at the start of your terminal line ✓
```

#### Step 2: Install Dependencies

```bash
# Install required packages
pip install -r requirements.txt

# Download the language model (for detecting names, emails, etc.)
python -m spacy download en_core_web_lg
# This takes ~1-2 minutes and downloads ~40MB
```

#### Step 3: Set Up Configuration

```bash
# Copy the example config
cp .env.example .env

# Edit .env file (use any text editor):
# Make sure these are set:
# REDIS_HOST=localhost
# REDIS_PORT=6379
# LLM_BASE_URL=http://localhost:11434  (for Ollama)
```

#### Step 4: Start Redis

Open a **new terminal window** (keep the first one open):

```bash
# If you have Redis installed locally:
redis-server

# OR use Docker:
docker run -p 6379:6379 redis:7-alpine
```

You should see: `Ready to accept connections`

#### Step 5: Start the FastAPI Server

Back in the **first terminal window**:

```bash
# Make sure (venv) is shown in the terminal
uvicorn main:app --reload --port 8000
```

You should see:
```
Uvicorn running on http://127.0.0.1:8000
Press CTRL+C to quit
```

#### Step 6: Test It! 🎉

Open a **third terminal window**:

```bash
# Check if the server is healthy
curl http://localhost:8000/health

# Try the main API
curl -X POST http://localhost:8000/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "My name is John and I love coding",
    "model": "llama3"
  }'
```

**Congrats!** You're running the project locally! 🎊

---

### Option 2: Docker (Recommended)

**Best for:** Development, testing without installing everything

**What is Docker?** 📦
Think of Docker like a **virtual computer** that contains everything your app needs. No installation hassles!

#### Prerequisites
```bash
# Install Docker Desktop
# Windows/Mac: Download from https://www.docker.com/products/docker-desktop
# Linux: sudo apt install docker.io docker-compose

# Verify installation
docker --version
docker-compose --version
```

#### Step 1: Create Environment File

```bash
# Copy example config
cp .env.example .env

# Check it has these settings:
# REDIS_HOST=redis        (NOT localhost, because Docker!)
# REDIS_PORT=6379
```

#### Step 2: Start Everything with Docker Compose

```bash
# This downloads images and starts the app + Redis
docker-compose up --build

# You should see:
# redis    | Ready to accept connections
# fastapi-app | Uvicorn running on http://0.0.0.0:8000
```

**What's happening?** 🚀
- `docker-compose` reads `docker-compose.yml`
- It starts TWO containers:
  1. **Redis** (data storage)
  2. **FastAPI app** (the main server)
- They can talk to each other automatically!

#### Step 3: Test It! 🎉

Open a **new terminal**:

```bash
# Check health
curl http://localhost:8000/health

# Try the API
curl -X POST http://localhost:8000/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Call me Alice, my email is alice@example.com",
    "model": "llama3"
  }'
```

#### Step 4: Stop Everything

Back in the original terminal: Press `CTRL+C`

```bash
# Clean up (optional)
docker-compose down
```

**That's it!** No leftover dependencies or mess. 🧹

---

### Option 3: Kubernetes (Production)

**Best for:** Running on servers, auto-scaling, professional deployments

**What is Kubernetes?** ☸️
Think of Kubernetes like a **factory manager** that automatically:
- Runs multiple copies of your app
- Restarts broken copies
- Scales up/down based on traffic
- Distributes load fairly

#### Prerequisites
```bash
# 1. Install kubectl (control Kubernetes)
# Download from: https://kubernetes.io/docs/tasks/tools/

# 2. Have a Kubernetes cluster
# Local options:
#   - Minikube: https://minikube.sigs.k8s.io/
#   - Docker Desktop: Enable in settings
# Cloud options:
#   - Google Cloud (GKE)
#   - Amazon (EKS)
#   - Azure (AKS)

# 3. Configure kubectl to connect
kubectl config current-context
# Should show your cluster name
```

#### Step 1: Prepare Your Container Image

**What is a container image?** 📦
It's like a **snapshot** of the app with all dependencies, saved as a file.

```bash
# Build the image
docker build -t pii-proxy:v1 .

# Push to a registry (so Kubernetes can download it)
# Example: Docker Hub
docker tag pii-proxy:v1 yourusername/pii-proxy:v1
docker push yourusername/pii-proxy:v1
```

#### Step 2: Update Kubernetes Configuration

Edit `k8s/deployment.yaml` and change the image:
```yaml
image: yourusername/pii-proxy:v1  # ← Change this
```

#### Step 3: Deploy to Kubernetes

```bash
# Create namespace (organize resources)
kubectl apply -f k8s/namespace.yaml

# Deploy everything
kubectl apply -f k8s/

# Watch pods start
kubectl get pods -n pii-proxy -w
# Press CTRL+C to stop watching
```

**What's deploying?** 🚀
- **3 copies** of your app (pods)
- **1 Redis** for data storage
- **Load balancer** to distribute traffic
- **Health checks** to restart broken copies
- **Auto-scaler** to add more copies if needed

#### Step 4: Access Your App

```bash
# Get the external IP
kubectl get svc pii-proxy-service -n pii-proxy

# Copy the EXTERNAL-IP value
# Example: 34.56.78.90

# Test the API
curl http://34.56.78.90/health

# Use the main API
curl -X POST http://34.56.78.90/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hi, I am Bob from accounting",
    "model": "llama3"
  }'
```

#### Step 5: Monitor Your Deployment

```bash
# View running pods
kubectl get pods -n pii-proxy

# View logs from a pod
kubectl logs <pod-name> -n pii-proxy

# View how many copies are running
kubectl get hpa -n pii-proxy

# Describe deployment for details
kubectl describe deployment pii-proxy -n pii-proxy
```

#### Step 6: Cleanup (Optional)

```bash
# Delete everything
kubectl delete namespace pii-proxy
```

---

## 📈 Understanding Scaling

### What is Scaling? 🆙

Imagine you own a pizza restaurant:
- **1 pizza maker** can make 20 pizzas per hour
- **Rush hour:** You get 100 orders per hour
- **Problem:** Your 1 pizza maker can't keep up! 😰
- **Solution:** Hire 5 pizza makers temporarily! They divide the work. 🚀

**Your app works the same way!**

### Horizontal Scaling (More Copies)

```
Low Traffic:
┌────────┐
│ App #1 │
└────────┘

High Traffic:
┌────────┐  ┌────────┐  ┌────────┐
│ App #1 │  │ App #2 │  │ App #3 │
└────────┘  └────────┘  └────────┘
  Load Balancer distributes requests fairly
```

### How It Happens Automatically

**Kubernetes HPA (Horizontal Pod Autoscaler)** is like a **smart manager**:

```
Monitor CPU Usage
    ↓
├─ CPU < 50% → "We have extra capacity"
│             → Remove 1 copy (save money 💰)
│
├─ CPU between 50-70% → "We're fine"
│                      → Keep current copies
│
└─ CPU > 70% → "We're getting busy!"
              → Add more copies (handle more requests 📈)

Similarly for Memory:
└─ Memory > 80% → Add more copies
```

### Real-World Example

```
Time: 9:00 AM - Morning coffee rush ☕
  Traffic: 1,000 requests/minute
  System adds copies: 3 → 5 → 7 → 10 (max)
  
Time: 2:00 PM - Afternoon lull 😴
  Traffic: 100 requests/minute
  System removes copies: 10 → 6 → 4 → 3 (min)
  
Result: Handles all load, saves money! 💰
```

### Scaling in Your Setup

| Setup | Scaling | Details |
|-------|---------|---------|
| **Local** | ❌ Manual | You start multiple `uvicorn` processes |
| **Docker Compose** | ❌ Manual | Can't auto-scale easily |
| **Kubernetes** | ✅ Automatic | HPA does it for you! |

**See scaling config:** Edit `k8s/hpa.yaml` to adjust min/max replicas and thresholds.

---

## 🔧 System-Level Features Explained

### 1. Health Checks (Is Everything OK?)

**What are they?** 🏥
Like a doctor checking your heart rate to make sure you're healthy!

```bash
# Kubernetes regularly checks:
curl http://app:8000/health

# Response should be:
{
  "status": "healthy",
  "redis_connection_status": "connected"
}
```

**Three types of checks:**

| Check | When | What It Does |
|-------|------|-------------|
| **Startup** | On boot | Waits for app to initialize (up to 2 minutes) |
| **Liveness** | Every 10s | If fails 3x, restart the pod |
| **Readiness** | Every 5s | If fails, remove from load balancer |

**Think of it like traffic lights:**
- 🟢 Green: "This copy is healthy, send requests here"
- 🔴 Red: "This copy is sick, don't send requests"

### 2. Connection Pooling (Efficient Reuse)

**What is it?** 🏊
Instead of creating a new connection to Redis for every request (wasteful), reuse connections from a pool.

```
Without Pooling (Wasteful):
Request #1: "Create connection → Use → Destroy"
Request #2: "Create connection → Use → Destroy"
Request #3: "Create connection → Use → Destroy"
Time: 3 seconds total ⏱️

With Pooling (Efficient):
Pre-create 50 connections
Request #1: "Grab connection #1 → Use → Return"
Request #2: "Grab connection #2 → Use → Return"
Request #3: "Grab connection #3 → Use → Return"
Time: 0.3 seconds total ⚡
```

**Your app has:** 50 pre-created Redis connections, reused across all requests

### 3. Graceful Shutdown

**What is it?** 👋
When stopping the app, don't abruptly kill requests. Let them finish!

```
User sends request
    ↓
App receives STOP signal (Ctrl+C or `kill`)
    ↓
App says: "Finish processing current requests (max 30 seconds)"
    ↓
New requests? "Sorry, stopping"
    ↓
Finish old requests or timeout
    ↓
Clean shutdown ✓
```

### 4. Resource Limits

**What are they?** 🎯
Kubernetes prevents one app from hogging all resources.

```
Without Limits:
Pod uses 100% CPU → Other pods can't run → System freezes ❌

With Limits:
┌──────────┐
│ Pod CPU: │ Max 1 CPU (1000m)
│ 300m     │ ← Currently using
│ out of   │ ← Room to grow
│ 1000m    │
└──────────┘
All pods get fair share ✓
```

**Your app's limits:**
- **CPU Request:** 200m (guaranteed)
- **CPU Limit:** 1000m (max allowed)
- **Memory Request:** 512Mi (guaranteed)
- **Memory Limit:** 1Gi (max allowed)

### 5. Anti-Affinity (Spread Out)

**What is it?** 🌍
Don't put all copies on the same server (that's risky!).

```
Bad (All Eggs in One Basket):
Server #1: [Pod] [Pod] [Pod]
Server #2: (empty)
If Server #1 crashes → All 3 pods die ❌

Good (Spread Out):
Server #1: [Pod]
Server #2: [Pod]
Server #3: [Pod]
If Server #1 crashes → Only 1 pod dies, others survive ✓
```

### 6. Persistent Storage (Don't Lose Data!)

**What is it?** 💾
Redis stores PII mappings, but if the pod crashes, that data is lost!

```
Without Persistent Storage:
Redis running
  ↓
Store mapping: [PERSON_1] = John
  ↓
Pod crashes
  ↓
Mapping lost! (stored only in RAM) ❌

With Persistent Volume (PV):
Redis running
  ↓
Store mapping: [PERSON_1] = John
  ↓
Also saves to disk
  ↓
Pod crashes
  ↓
New pod starts, reads mapping from disk ✓
```

**Your setup:** 10Gi persistent volume for Redis (keeps data safe!)

### 7. Load Balancer

**What is it?** ⚖️
Distributes incoming traffic fairly among multiple copies.

```
100 requests come in
    ↓
Load Balancer receives them
    ↓
┌────────┐  ┌────────┐  ┌────────┐
│ App #1 │  │ App #2 │  │ App #3 │
│ 33 req │  │ 33 req │  │ 34 req │
└────────┘  └────────┘  └────────┘
    ↓           ↓           ↓
   Route      Route       Route
  traffic    traffic     traffic
   back to   back to     back to
   client    client      client
```

---

## 🆘 Beginner Troubleshooting

### Local Machine Issues

**"Command 'python' not found"**
```bash
# You might need to use python3 instead
python3 --version
# If it works, use python3 everywhere instead of python
```

**"ModuleNotFoundError: No module named 'fastapi'"**
```bash
# You forgot to activate virtual environment!
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate
# Should show (venv) before your prompt
```

**"Redis connection refused"**
```bash
# Redis isn't running. Start it:
redis-server

# OR use Docker:
docker run -p 6379:6379 redis:7-alpine
```

**"Address already in use"**
```bash
# Port 8000 is already being used
# Option 1: Use a different port
uvicorn main:app --port 8001

# Option 2: Kill the process using port 8000
# Mac/Linux:
lsof -i :8000
kill -9 <PID>
# Windows: Use Task Manager
```

### Docker Issues

**"Cannot connect to Docker daemon"**
```bash
# Docker isn't running
# Solution: Start Docker Desktop (Mac/Windows) or service (Linux)
# On Linux:
sudo service docker start
```

**"image not found"**
```bash
# Docker is looking for an image it doesn't have
# Solution: Build it first
docker-compose up --build
```

**"Port 6379 already in use"**
```bash
# Redis container can't use that port
# In docker-compose.yml, change port mapping:
# ports:
#   - "6380:6379"  # Use 6380 instead of 6379
```

### Kubernetes Issues

**"connection refused" in kubectl**
```bash
# kubectl can't connect to cluster
# Check current context:
kubectl config current-context

# Switch context if needed:
kubectl config get-contexts
kubectl config use-context <context-name>
```

**"pod is stuck in pending"**
```bash
# Check what's wrong:
kubectl describe pod <pod-name> -n pii-proxy

# Usually means: Not enough resources, image not found, or waiting for dependencies
```

**"LoadBalancer pending external IP"**
```bash
# On local cluster (Minikube, Docker Desktop):
# Use port-forward instead:
kubectl port-forward svc/pii-proxy-service 8000:80 -n pii-proxy
# Access at: http://localhost:8000
```

**"High CPU or Memory usage"**
```bash
# Check what's using resources:
kubectl top pods -n pii-proxy

# Check node resources:
kubectl top nodes

# If pods are using too much: Increase resource limits in k8s/deployment.yaml
```

---

## 📊 Quick Reference Table

| Task | Local | Docker | Kubernetes |
|------|-------|--------|------------|
| Install | Python 3.11+ | Docker Desktop | kubectl + cluster |
| Start | `uvicorn main:app` | `docker-compose up` | `kubectl apply -f k8s/` |
| Stop | Ctrl+C | Ctrl+C | `kubectl delete namespace pii-proxy` |
| View Logs | Terminal output | `docker logs <container>` | `kubectl logs <pod>` |
| Scale | Manual (restart) | Manual (docker-compose scale) | Automatic (HPA) |
| Auto-restart | ❌ | ❌ | ✅ (Kubernetes) |
| URL | `localhost:8000` | `localhost:8000` | External IP |
| Best For | Development | Dev/Testing | Production |

---

## 🎓 Next Steps

1. **Start with Option 1 (Local)** - Understand how the app works
2. **Try Option 2 (Docker)** - See containerization in action
3. **Explore Option 3 (Kubernetes)** - Learn production deployment
4. **Read the main [README.md](../README.md)** - Understand the full project
5. **Check [scripts/README.md](../scripts/README.md)** - Run tests and benchmarks

---

## 💡 Key Takeaways

✅ **Local = Learning** (simplest, most direct)
✅ **Docker = Convenience** (no install mess, reproducible)
✅ **Kubernetes = Production** (auto-scaling, high availability)

✅ **Scaling = Having multiple copies handle requests** (Kubernetes does this automatically)

✅ **System Features = Make the app reliable and efficient**
   - Health checks: Detect broken copies
   - Connection pooling: Reuse connections
   - Load balancing: Distribute traffic
   - Persistent storage: Keep data safe
   - Resource limits: Fair sharing

---

## 🤔 Still Have Questions?

Check the **[Main README](../README.md)** for:
- API documentation with examples
- Advanced configuration
- Troubleshooting guide
- FAQ section

Good luck! Happy learning! 🚀

---

**Built to make privacy-preserving AI accessible to everyone! ❤️**
=======
# Beginner's Guide to Privacy-Preserving LLM Proxy

Welcome! This guide will help you understand and run the PII Proxy project in all three ways: **locally, with Docker, or on Kubernetes**. No prior experience needed! 🚀

---

## 📚 Table of Contents

1. [What is This Project?](#what-is-this-project)
2. [How Does It Work? (Simple Explanation)](#how-does-it-work-simple-explanation)
3. [System Architecture Overview](#system-architecture-overview)
4. [Running the Project](#running-the-project)
   - [Option 1: Local Machine (Simplest)](#option-1-local-machine-simplest)
   - [Option 2: Docker (Recommended)](#option-2-docker-recommended)
   - [Option 3: Kubernetes (Production)](#option-3-kubernetes-production)
5. [Understanding Scaling](#understanding-scaling)
6. [System-Level Features Explained](#system-level-features-explained)
7. [Beginner Troubleshooting](#beginner-troubleshooting)

---

## 🤔 What is This Project?

Imagine you're using ChatGPT and you ask it: **"My name is John Smith, can you write a thank you email?"**

### The Problem 😟
- ChatGPT sees your real name "John Smith"
- That data gets sent to OpenAI's servers
- Your boss Jane might also see it if you paste the response
- **Your private information is exposed!**

### The Solution 🛡️
This project is like a **security guard** between you and ChatGPT:

1. **Detects** your private info: "John Smith" → ⚠️ Private name found!
2. **Replaces** it with a code: "John Smith" → `[PERSON_1]`
3. **Sends safe version** to ChatGPT: `[PERSON_1], can you write a thank you email?`
4. **Gets response** from ChatGPT with the code still in it
5. **Restores** your name: `[PERSON_1]` → "John Smith"
6. **Gives you the final result** safely!

```
You: "My name is John Smith..."
     ↓
[Security Guard detects "John Smith"]
     ↓
ChatGPT sees: "[PERSON_1]..."
     ↓
ChatGPT responds: "Dear [PERSON_1], thank you..."
     ↓
[Security Guard restores "John Smith"]
     ↓
You get: "Dear John Smith, thank you..."
```

---

## 🔄 How Does It Work? (Simple Explanation)

### The 4 Steps

#### Step 1: **Detection** 🔍
The system reads your text and looks for sensitive information:
- **Names:** "John Doe", "Jane Smith"
- **Emails:** "john@company.com"
- **Phone numbers:** "+1-555-123-4567"
- **Social Security Numbers:** "123-45-6789"

**Think of it like:** A spell-checker that spots private info instead of typos.

#### Step 2: **Redaction** 🔒
Private info is replaced with numbered placeholders:
```
BEFORE: "Contact my boss Jane at jane@company.com"
AFTER:  "Contact my boss [PERSON_1] at [EMAIL_1]"
```

**The mapping is saved** (in Redis):
```
[PERSON_1] = Jane
[EMAIL_1] = jane@company.com
```

#### Step 3: **LLM Query** 💬
The safe version goes to ChatGPT/Ollama:
```
INPUT:  "Contact my boss [PERSON_1] at [EMAIL_1]"
OUTPUT: "You can email [PERSON_1] at [EMAIL_1] to reach your boss"
```

**ChatGPT never sees the real names!**

#### Step 4: **Restoration** ✨
Placeholders are replaced with real values:
```
LLM RESPONSE: "You can email [PERSON_1] at [EMAIL_1]..."
FINAL OUTPUT: "You can email Jane at jane@company.com..."
```

---

## 🏗️ System Architecture Overview

### What Are the Moving Parts?

Think of the system like a **restaurant kitchen**:

```
┌──────────────┐
│    You       │  ← Customer (places order)
└──────┬───────┘
       │ "Help me write an email"
       ↓
┌──────────────────┐
│  FastAPI Server  │  ← Front desk (takes your order)
│  (Security      │    Detects: "John" → Needs redacting!
│   Guard)         │
└──────┬───────────┘
       │ 
    ┌──┴──┐ ┌──────────┐
    ↓     ↓ ↓          ↓
   PII   REDIS      LLM
  Handler Storage  (ChatGPT)
    ↓     ↓ ↓          ↓
    └──┬──┘ └──────────┘
       │
       ↓
    Final Response
    (Safe with
     real names!)
```

### The Three Core Components

| Component | What It Does | Restaurant Analogy |
|-----------|-------------|---------------------|
| **FastAPI Server** | Receives requests, coordinates everything | Front desk - takes orders |
| **PII Handler** | Detects and redacts private info | Kitchen prep - cleans ingredients |
| **Redis Storage** | Remembers what we redacted and restores it | Pantry - stores ingredients for later |
| **LLM Client** | Sends safe text to ChatGPT, gets response | Actual cooking |

---

## 🚀 Running the Project

### Option 1: Local Machine (Simplest)

**Best for:** Learning, testing, development

#### Prerequisites Check
```bash
# Check if Python is installed
python --version
# Should show: Python 3.11 or higher

# Check if pip (package manager) is installed
pip --version

# Check if Redis is available
redis-server --version
# OR use Docker: docker run -p 6379:6379 redis:7-alpine
```

#### Step 1: Create Virtual Environment

**What is a virtual environment?** 🐍
Think of it like a separate Python workspace for this project, so it doesn't mess with your other projects.

```bash
# Create the virtual environment
python -m venv venv

# Activate it
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# You should see (venv) at the start of your terminal line ✓
```

#### Step 2: Install Dependencies

```bash
# Install required packages
pip install -r requirements.txt

# Download the language model (for detecting names, emails, etc.)
python -m spacy download en_core_web_lg
# This takes ~1-2 minutes and downloads ~40MB
```

#### Step 3: Set Up Configuration

```bash
# Copy the example config
cp .env.example .env

# Edit .env file (use any text editor):
# Make sure these are set:
# REDIS_HOST=localhost
# REDIS_PORT=6379
# LLM_BASE_URL=http://localhost:11434  (for Ollama)
```

#### Step 4: Start Redis

Open a **new terminal window** (keep the first one open):

```bash
# If you have Redis installed locally:
redis-server

# OR use Docker:
docker run -p 6379:6379 redis:7-alpine
```

You should see: `Ready to accept connections`

#### Step 5: Start the FastAPI Server

Back in the **first terminal window**:

```bash
# Make sure (venv) is shown in the terminal
uvicorn main:app --reload --port 8000
```

You should see:
```
Uvicorn running on http://127.0.0.1:8000
Press CTRL+C to quit
```

#### Step 6: Test It! 🎉

Open a **third terminal window**:

```bash
# Check if the server is healthy
curl http://localhost:8000/health

# Try the main API
curl -X POST http://localhost:8000/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "My name is John and I love coding",
    "model": "llama3"
  }'
```

**Congrats!** You're running the project locally! 🎊

---

### Option 2: Docker (Recommended)

**Best for:** Development, testing without installing everything

**What is Docker?** 📦
Think of Docker like a **virtual computer** that contains everything your app needs. No installation hassles!

#### Prerequisites
```bash
# Install Docker Desktop
# Windows/Mac: Download from https://www.docker.com/products/docker-desktop
# Linux: sudo apt install docker.io docker-compose

# Verify installation
docker --version
docker-compose --version
```

#### Step 1: Create Environment File

```bash
# Copy example config
cp .env.example .env

# Check it has these settings:
# REDIS_HOST=redis        (NOT localhost, because Docker!)
# REDIS_PORT=6379
```

#### Step 2: Start Everything with Docker Compose

```bash
# This downloads images and starts the app + Redis
docker-compose up --build

# You should see:
# redis    | Ready to accept connections
# fastapi-app | Uvicorn running on http://0.0.0.0:8000
```

**What's happening?** 🚀
- `docker-compose` reads `docker-compose.yml`
- It starts TWO containers:
  1. **Redis** (data storage)
  2. **FastAPI app** (the main server)
- They can talk to each other automatically!

#### Step 3: Test It! 🎉

Open a **new terminal**:

```bash
# Check health
curl http://localhost:8000/health

# Try the API
curl -X POST http://localhost:8000/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Call me Alice, my email is alice@example.com",
    "model": "llama3"
  }'
```

#### Step 4: Stop Everything

Back in the original terminal: Press `CTRL+C`

```bash
# Clean up (optional)
docker-compose down
```

**That's it!** No leftover dependencies or mess. 🧹

---

### Option 3: Kubernetes (Production)

**Best for:** Running on servers, auto-scaling, professional deployments

**What is Kubernetes?** ☸️
Think of Kubernetes like a **factory manager** that automatically:
- Runs multiple copies of your app
- Restarts broken copies
- Scales up/down based on traffic
- Distributes load fairly

#### Prerequisites
```bash
# 1. Install kubectl (control Kubernetes)
# Download from: https://kubernetes.io/docs/tasks/tools/

# 2. Have a Kubernetes cluster
# Local options:
#   - Minikube: https://minikube.sigs.k8s.io/
#   - Docker Desktop: Enable in settings
# Cloud options:
#   - Google Cloud (GKE)
#   - Amazon (EKS)
#   - Azure (AKS)

# 3. Configure kubectl to connect
kubectl config current-context
# Should show your cluster name
```

#### Step 1: Prepare Your Container Image

**What is a container image?** 📦
It's like a **snapshot** of the app with all dependencies, saved as a file.

```bash
# Build the image
docker build -t pii-proxy:v1 .

# Push to a registry (so Kubernetes can download it)
# Example: Docker Hub
docker tag pii-proxy:v1 yourusername/pii-proxy:v1
docker push yourusername/pii-proxy:v1
```

#### Step 2: Update Kubernetes Configuration

Edit `k8s/deployment.yaml` and change the image:
```yaml
image: yourusername/pii-proxy:v1  # ← Change this
```

#### Step 3: Deploy to Kubernetes

```bash
# Create namespace (organize resources)
kubectl apply -f k8s/namespace.yaml

# Deploy everything
kubectl apply -f k8s/

# Watch pods start
kubectl get pods -n pii-proxy -w
# Press CTRL+C to stop watching
```

**What's deploying?** 🚀
- **3 copies** of your app (pods)
- **1 Redis** for data storage
- **Load balancer** to distribute traffic
- **Health checks** to restart broken copies
- **Auto-scaler** to add more copies if needed

#### Step 4: Access Your App

```bash
# Get the external IP
kubectl get svc pii-proxy-service -n pii-proxy

# Copy the EXTERNAL-IP value
# Example: 34.56.78.90

# Test the API
curl http://34.56.78.90/health

# Use the main API
curl -X POST http://34.56.78.90/api/v1/proxy/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hi, I am Bob from accounting",
    "model": "llama3"
  }'
```

#### Step 5: Monitor Your Deployment

```bash
# View running pods
kubectl get pods -n pii-proxy

# View logs from a pod
kubectl logs <pod-name> -n pii-proxy

# View how many copies are running
kubectl get hpa -n pii-proxy

# Describe deployment for details
kubectl describe deployment pii-proxy -n pii-proxy
```

#### Step 6: Cleanup (Optional)

```bash
# Delete everything
kubectl delete namespace pii-proxy
```

---

## 📈 Understanding Scaling

### What is Scaling? 🆙

Imagine you own a pizza restaurant:
- **1 pizza maker** can make 20 pizzas per hour
- **Rush hour:** You get 100 orders per hour
- **Problem:** Your 1 pizza maker can't keep up! 😰
- **Solution:** Hire 5 pizza makers temporarily! They divide the work. 🚀

**Your app works the same way!**

### Horizontal Scaling (More Copies)

```
Low Traffic:
┌────────┐
│ App #1 │
└────────┘

High Traffic:
┌────────┐  ┌────────┐  ┌────────┐
│ App #1 │  │ App #2 │  │ App #3 │
└────────┘  └────────┘  └────────┘
  Load Balancer distributes requests fairly
```

### How It Happens Automatically

**Kubernetes HPA (Horizontal Pod Autoscaler)** is like a **smart manager**:

```
Monitor CPU Usage
    ↓
├─ CPU < 50% → "We have extra capacity"
│             → Remove 1 copy (save money 💰)
│
├─ CPU between 50-70% → "We're fine"
│                      → Keep current copies
│
└─ CPU > 70% → "We're getting busy!"
              → Add more copies (handle more requests 📈)

Similarly for Memory:
└─ Memory > 80% → Add more copies
```

### Real-World Example

```
Time: 9:00 AM - Morning coffee rush ☕
  Traffic: 1,000 requests/minute
  System adds copies: 3 → 5 → 7 → 10 (max)
  
Time: 2:00 PM - Afternoon lull 😴
  Traffic: 100 requests/minute
  System removes copies: 10 → 6 → 4 → 3 (min)
  
Result: Handles all load, saves money! 💰
```

### Scaling in Your Setup

| Setup | Scaling | Details |
|-------|---------|---------|
| **Local** | ❌ Manual | You start multiple `uvicorn` processes |
| **Docker Compose** | ❌ Manual | Can't auto-scale easily |
| **Kubernetes** | ✅ Automatic | HPA does it for you! |

**See scaling config:** Edit `k8s/hpa.yaml` to adjust min/max replicas and thresholds.

---

## 🔧 System-Level Features Explained

### 1. Health Checks (Is Everything OK?)

**What are they?** 🏥
Like a doctor checking your heart rate to make sure you're healthy!

```bash
# Kubernetes regularly checks:
curl http://app:8000/health

# Response should be:
{
  "status": "healthy",
  "redis_connection_status": "connected"
}
```

**Three types of checks:**

| Check | When | What It Does |
|-------|------|-------------|
| **Startup** | On boot | Waits for app to initialize (up to 2 minutes) |
| **Liveness** | Every 10s | If fails 3x, restart the pod |
| **Readiness** | Every 5s | If fails, remove from load balancer |

**Think of it like traffic lights:**
- 🟢 Green: "This copy is healthy, send requests here"
- 🔴 Red: "This copy is sick, don't send requests"

### 2. Connection Pooling (Efficient Reuse)

**What is it?** 🏊
Instead of creating a new connection to Redis for every request (wasteful), reuse connections from a pool.

```
Without Pooling (Wasteful):
Request #1: "Create connection → Use → Destroy"
Request #2: "Create connection → Use → Destroy"
Request #3: "Create connection → Use → Destroy"
Time: 3 seconds total ⏱️

With Pooling (Efficient):
Pre-create 50 connections
Request #1: "Grab connection #1 → Use → Return"
Request #2: "Grab connection #2 → Use → Return"
Request #3: "Grab connection #3 → Use → Return"
Time: 0.3 seconds total ⚡
```

**Your app has:** 50 pre-created Redis connections, reused across all requests

### 3. Graceful Shutdown

**What is it?** 👋
When stopping the app, don't abruptly kill requests. Let them finish!

```
User sends request
    ↓
App receives STOP signal (Ctrl+C or `kill`)
    ↓
App says: "Finish processing current requests (max 30 seconds)"
    ↓
New requests? "Sorry, stopping"
    ↓
Finish old requests or timeout
    ↓
Clean shutdown ✓
```

### 4. Resource Limits

**What are they?** 🎯
Kubernetes prevents one app from hogging all resources.

```
Without Limits:
Pod uses 100% CPU → Other pods can't run → System freezes ❌

With Limits:
┌──────────┐
│ Pod CPU: │ Max 1 CPU (1000m)
│ 300m     │ ← Currently using
│ out of   │ ← Room to grow
│ 1000m    │
└──────────┘
All pods get fair share ✓
```

**Your app's limits:**
- **CPU Request:** 200m (guaranteed)
- **CPU Limit:** 1000m (max allowed)
- **Memory Request:** 512Mi (guaranteed)
- **Memory Limit:** 1Gi (max allowed)

### 5. Anti-Affinity (Spread Out)

**What is it?** 🌍
Don't put all copies on the same server (that's risky!).

```
Bad (All Eggs in One Basket):
Server #1: [Pod] [Pod] [Pod]
Server #2: (empty)
If Server #1 crashes → All 3 pods die ❌

Good (Spread Out):
Server #1: [Pod]
Server #2: [Pod]
Server #3: [Pod]
If Server #1 crashes → Only 1 pod dies, others survive ✓
```

### 6. Persistent Storage (Don't Lose Data!)

**What is it?** 💾
Redis stores PII mappings, but if the pod crashes, that data is lost!

```
Without Persistent Storage:
Redis running
  ↓
Store mapping: [PERSON_1] = John
  ↓
Pod crashes
  ↓
Mapping lost! (stored only in RAM) ❌

With Persistent Volume (PV):
Redis running
  ↓
Store mapping: [PERSON_1] = John
  ↓
Also saves to disk
  ↓
Pod crashes
  ↓
New pod starts, reads mapping from disk ✓
```

**Your setup:** 10Gi persistent volume for Redis (keeps data safe!)

### 7. Load Balancer

**What is it?** ⚖️
Distributes incoming traffic fairly among multiple copies.

```
100 requests come in
    ↓
Load Balancer receives them
    ↓
┌────────┐  ┌────────┐  ┌────────┐
│ App #1 │  │ App #2 │  │ App #3 │
│ 33 req │  │ 33 req │  │ 34 req │
└────────┘  └────────┘  └────────┘
    ↓           ↓           ↓
   Route      Route       Route
  traffic    traffic     traffic
   back to   back to     back to
   client    client      client
```

---

## 🆘 Beginner Troubleshooting

### Local Machine Issues

**"Command 'python' not found"**
```bash
# You might need to use python3 instead
python3 --version
# If it works, use python3 everywhere instead of python
```

**"ModuleNotFoundError: No module named 'fastapi'"**
```bash
# You forgot to activate virtual environment!
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate
# Should show (venv) before your prompt
```

**"Redis connection refused"**
```bash
# Redis isn't running. Start it:
redis-server

# OR use Docker:
docker run -p 6379:6379 redis:7-alpine
```

**"Address already in use"**
```bash
# Port 8000 is already being used
# Option 1: Use a different port
uvicorn main:app --port 8001

# Option 2: Kill the process using port 8000
# Mac/Linux:
lsof -i :8000
kill -9 <PID>
# Windows: Use Task Manager
```

### Docker Issues

**"Cannot connect to Docker daemon"**
```bash
# Docker isn't running
# Solution: Start Docker Desktop (Mac/Windows) or service (Linux)
# On Linux:
sudo service docker start
```

**"image not found"**
```bash
# Docker is looking for an image it doesn't have
# Solution: Build it first
docker-compose up --build
```

**"Port 6379 already in use"**
```bash
# Redis container can't use that port
# In docker-compose.yml, change port mapping:
# ports:
#   - "6380:6379"  # Use 6380 instead of 6379
```

### Kubernetes Issues

**"connection refused" in kubectl**
```bash
# kubectl can't connect to cluster
# Check current context:
kubectl config current-context

# Switch context if needed:
kubectl config get-contexts
kubectl config use-context <context-name>
```

**"pod is stuck in pending"**
```bash
# Check what's wrong:
kubectl describe pod <pod-name> -n pii-proxy

# Usually means: Not enough resources, image not found, or waiting for dependencies
```

**"LoadBalancer pending external IP"**
```bash
# On local cluster (Minikube, Docker Desktop):
# Use port-forward instead:
kubectl port-forward svc/pii-proxy-service 8000:80 -n pii-proxy
# Access at: http://localhost:8000
```

**"High CPU or Memory usage"**
```bash
# Check what's using resources:
kubectl top pods -n pii-proxy

# Check node resources:
kubectl top nodes

# If pods are using too much: Increase resource limits in k8s/deployment.yaml
```

---

## 📊 Quick Reference Table

| Task | Local | Docker | Kubernetes |
|------|-------|--------|------------|
| Install | Python 3.11+ | Docker Desktop | kubectl + cluster |
| Start | `uvicorn main:app` | `docker-compose up` | `kubectl apply -f k8s/` |
| Stop | Ctrl+C | Ctrl+C | `kubectl delete namespace pii-proxy` |
| View Logs | Terminal output | `docker logs <container>` | `kubectl logs <pod>` |
| Scale | Manual (restart) | Manual (docker-compose scale) | Automatic (HPA) |
| Auto-restart | ❌ | ❌ | ✅ (Kubernetes) |
| URL | `localhost:8000` | `localhost:8000` | External IP |
| Best For | Development | Dev/Testing | Production |

---

## 🧪 Running the K8s Stress Test

**What is this?** 📊
The stress test sends 100+ concurrent requests to your Kubernetes deployment to verify it handles high traffic properly. It measures:

| Metric | What It Tells You |
|--------|-------------------|
| **Success Rate** | Are all requests completing? (Target: >99%) |
| **p95/p99 Latency** | How fast are 95-99% of requests? |
| **Redaction Recall** | Did any PII leak to the LLM? (Target: >99%) |
| **Restoration Success** | Were placeholders correctly restored? (Target: >99%) |
| **Throughput** | How many requests per second? |

### Prerequisites

```bash
# Install Python dependencies
pip install httpx asyncio

# Make sure your K8s deployment is running
kubectl get pods -n pii-proxy
# Should show 3 running pods
```

### Step 1: Get Your Service IP

```bash
# Get the external IP (LoadBalancer)
kubectl get svc pii-proxy-service -n pii-proxy

# Copy the EXTERNAL-IP (e.g., 34.56.78.90)
```

### Step 2: Run the Stress Test

```bash
# Run with your service IP
python scripts/k8s_stress_test.py --service-ip 34.56.78.90

# For local testing (port-forward)
python scripts/k8s_stress_test.py --service-ip localhost --port 8000

# Custom configuration
python scripts/k8s_stress_test.py --service-ip 34.56.78.90 --requests 200 --concurrency 100
```

### Understanding the Output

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

### What to Watch For

| Issue | Symptom | Solution |
|-------|---------|----------|
| **Pods crashing** | Success Rate < 95% | Check logs: `kubectl logs <pod>` |
| **Slow responses** | p99 > 2000ms | Scale up: `kubectl scale deployment pii-proxy --replicas=5` |
| **PII leaking** | Redaction Recall < 99% | Check PII handler logic |
| **Restoration fails** | Restoration < 99% | Check Redis connection |

### View Results Later

```bash
# Results are saved to JSON
cat k8s_stress_test_results.json
```

---

## 🎓 Next Steps

1. **Start with Option 1 (Local)** - Understand how the app works
2. **Try Option 2 (Docker)** - See containerization in action
3. **Explore Option 3 (Kubernetes)** - Learn production deployment
4. **Read the main [README.md](../README.md)** - Understand the full project
5. **Check [scripts/README.md](../scripts/README.md)** - Run tests and benchmarks

---

## 💡 Key Takeaways

✅ **Local = Learning** (simplest, most direct)
✅ **Docker = Convenience** (no install mess, reproducible)
✅ **Kubernetes = Production** (auto-scaling, high availability)

✅ **Scaling = Having multiple copies handle requests** (Kubernetes does this automatically)

✅ **System Features = Make the app reliable and efficient**
   - Health checks: Detect broken copies
   - Connection pooling: Reuse connections
   - Load balancing: Distribute traffic
   - Persistent storage: Keep data safe
   - Resource limits: Fair sharing

---

## 🤔 Still Have Questions?

Check the **[Main README](../README.md)** for:
- API documentation with examples
- Advanced configuration
- Troubleshooting guide
- FAQ section

Good luck! Happy learning! 🚀

---

**Built to make privacy-preserving AI accessible to everyone! ❤️**
>>>>>>> 4393314 (stress test in kubernetess added)
