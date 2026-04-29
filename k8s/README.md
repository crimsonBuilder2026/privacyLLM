# PII Proxy - Kubernetes Deployment Guide

This directory contains all Kubernetes manifests for deploying the PII Proxy microservice.

## Files Overview

### Core Manifests
- **namespace.yaml** - Creates the `pii-proxy` namespace
- **configmap.yaml** - Non-sensitive configuration (Redis host, LLM settings)
- **secret.yaml** - Sensitive data (API keys, passwords)
- **serviceaccount.yaml** - Kubernetes service account for the app

### FastAPI App
- **deployment.yaml** - Main app deployment (3 replicas, probes, resource limits)
- **service.yaml** - LoadBalancer service for external access
- **hpa.yaml** - HorizontalPodAutoscaler (3-10 replicas based on CPU/memory)

### Redis
- **redis-deployment.yaml** - Redis deployment with persistent storage
- **redis-service.yaml** - Redis ClusterIP service

### Pod Protection
- **pod-disruption-budget.yaml** - Ensures minimum 2 replicas during disruptions

## Quick Start

### 1. Update Container Image
Edit `deployment.yaml` and set your image:
```yaml
image: your-registry/pii-proxy:latest
```

### 2. Configure Secrets
Edit `secret.yaml` with your actual values:
```yaml
LLM_API_KEY: "your-api-key-here"
REDIS_PASSWORD: "your-redis-password"  # if applicable
```

### 3. Deploy to Kubernetes
```bash
# Deploy all manifests
kubectl apply -f k8s/

# Verify deployment
kubectl get pods -n pii-proxy
kubectl get svc -n pii-proxy

# Check deployment status
kubectl rollout status deployment/pii-proxy -n pii-proxy
```

### 4. Access the Service
```bash
# Get external IP
kubectl get svc pii-proxy-service -n pii-proxy

# Access the API
curl http://<EXTERNAL-IP>/health
curl http://<EXTERNAL-IP>/api/v1/proxy/chat \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"text": "Your text here", "model": "llama3"}'
```

## Deployment Details

### FastAPI App (deployment.yaml)
- **Replicas**: 3 (initial), scales to 10 with HPA
- **Probes**:
  - Liveness: Restarts unhealthy pods
  - Readiness: Removes from load balancer if not ready
  - Startup: Gives app 150s to initialize
- **Resource Limits**:
  - Requests: 200m CPU, 512Mi memory
  - Limits: 1000m CPU, 1Gi memory
- **Security**: Runs as non-root user
- **High Availability**: Anti-affinity spreads pods across nodes

### Redis (redis-deployment.yaml)
- **Single replica** with persistent storage (PVC)
- **Storage**: 10Gi persistent volume
- **Health checks**: Liveness, readiness, and startup probes
- **Data persistence**: AOF (Append-Only File) enabled
- **Security**: Non-root, read-only filesystem

### Auto-scaling (hpa.yaml)
- **Min replicas**: 3
- **Max replicas**: 10
- **Triggers**:
  - CPU > 70% → scale up
  - Memory > 80% → scale up
  - Scale down after 5 minutes of low usage

### High Availability
- **Pod Disruption Budget**: Maintains minimum 2 replicas during node maintenance
- **Anti-affinity**: Spreads pods across nodes
- **Service**: LoadBalancer distributes traffic
- **Graceful shutdown**: 30s termination grace period

## Monitoring & Debugging

### Check Pod Status
```bash
kubectl get pods -n pii-proxy
kubectl describe pod <pod-name> -n pii-proxy
kubectl logs <pod-name> -n pii-proxy
```

### View HPA Status
```bash
kubectl get hpa -n pii-proxy
kubectl describe hpa pii-proxy-hpa -n pii-proxy
```

### Port Forward for Local Access
```bash
kubectl port-forward svc/pii-proxy-service 8000:80 -n pii-proxy
curl http://localhost:8000/health
```

### Exec into Pod
```bash
kubectl exec -it <pod-name> -n pii-proxy -- /bin/sh
```

## Configuration

### Environment Variables
Update `configmap.yaml` to configure:
- `REDIS_HOST` / `REDIS_PORT` / `REDIS_DB`
- `LLM_BASE_URL` / `LLM_MODEL` / `LLM_TIMEOUT`
- `DEBUG`, `LOG_LEVEL`, `WORKERS`

### Resource Limits
Adjust in `deployment.yaml` based on your cluster:
- For high-load: Increase `requests` and `limits`
- For low-load: Decrease to save resources

### Auto-scaling Thresholds
Edit `hpa.yaml` to adjust:
- CPU target utilization (default: 70%)
- Memory target utilization (default: 80%)
- Min/max replicas

## Security Best Practices

✅ **Already Configured:**
- Non-root containers
- Read-only filesystems
- Security contexts
- Network policies via service accounts
- Pod disruption budgets

⚠️ **Consider Adding:**
- Network policies to restrict traffic
- Ingress with SSL/TLS termination
- RBAC rules for service accounts
- Secret encryption at rest

## Cleanup

Remove all PII Proxy resources:
```bash
kubectl delete namespace pii-proxy
```

## Troubleshooting

### Pods not starting
```bash
# Check events
kubectl describe pod <pod-name> -n pii-proxy

# Check resource availability
kubectl describe nodes

# Check probes
kubectl logs <pod-name> -n pii-proxy
```

### Redis connection issues
```bash
# Check Redis pod
kubectl get pod -l app=redis -n pii-proxy

# Check service
kubectl get svc redis-service -n pii-proxy

# Test connectivity
kubectl exec -it <pod-name> -n pii-proxy -- redis-cli -h redis-service ping
```

### High latency
- Check HPA status for scaling
- Monitor pod resource usage
- Check node capacity
- Verify Redis performance

## Production Checklist

- [ ] Update container image to production tag
- [ ] Configure actual API keys in secret.yaml
- [ ] Set appropriate resource limits
- [ ] Configure HPA thresholds for your workload
- [ ] Enable monitoring/metrics collection
- [ ] Set up log aggregation
- [ ] Configure backup for Redis PVC
- [ ] Test disaster recovery procedures
- [ ] Set up ingress with TLS
- [ ] Configure network policies
