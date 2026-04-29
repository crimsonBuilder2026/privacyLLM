#!/bin/bash
# Quick deployment script for PII Proxy on Kubernetes

set -e

echo "==================================="
echo "PII Proxy Kubernetes Deployment"
echo "==================================="

# Check if kubectl is installed
if ! command -v kubectl &> /dev/null; then
    echo "❌ kubectl not found. Please install kubectl."
    exit 1
fi

# Check cluster connection
echo "🔍 Checking Kubernetes cluster..."
if ! kubectl cluster-info &> /dev/null; then
    echo "❌ Cannot connect to Kubernetes cluster"
    exit 1
fi

echo "✓ Connected to cluster: $(kubectl config current-context)"

# Create namespace
echo ""
echo "📦 Creating namespace..."
kubectl apply -f namespace.yaml

# Create secrets and configmaps
echo "🔐 Creating ConfigMap and Secrets..."
kubectl apply -f configmap.yaml
kubectl apply -f secret.yaml

# Create service account
echo "👤 Creating Service Account..."
kubectl apply -f serviceaccount.yaml

# Deploy Redis
echo ""
echo "🔴 Deploying Redis..."
kubectl apply -f redis-deployment.yaml
kubectl apply -f redis-service.yaml
echo "⏳ Waiting for Redis to be ready..."
kubectl rollout status deployment/redis -n pii-proxy --timeout=5m

# Deploy PII Proxy
echo ""
echo "🚀 Deploying PII Proxy..."
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
echo "⏳ Waiting for PII Proxy to be ready..."
kubectl rollout status deployment/pii-proxy -n pii-proxy --timeout=5m

# Deploy HPA and PDB
echo ""
echo "📊 Configuring autoscaling..."
kubectl apply -f hpa.yaml
kubectl apply -f pod-disruption-budget.yaml

echo ""
echo "==================================="
echo "✅ Deployment Complete!"
echo "==================================="
echo ""

# Get service information
echo "📍 Service Information:"
kubectl get svc -n pii-proxy
echo ""

echo "🌐 Get your service URL with:"
echo "   kubectl get svc pii-proxy-service -n pii-proxy"
echo ""

echo "📊 Monitor deployment with:"
echo "   kubectl get pods -n pii-proxy -w"
echo ""

echo "📝 View logs with:"
echo "   kubectl logs -f deployment/pii-proxy -n pii-proxy"
echo ""

echo "🔄 Check HPA status with:"
echo "   kubectl get hpa -n pii-proxy"
echo ""

echo "🧹 To cleanup, run:"
echo "   kubectl delete namespace pii-proxy"
