# Setup and Deployment Guide

Complete step-by-step instructions for deploying AURA in a local Kind cluster.

## Prerequisites

### Install Required Tools

**macOS (Homebrew)**:
```bash
brew install --cask docker
brew install kind kubectl python3
```

**Ubuntu/Debian**:
```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
curl -L https://kind.sigs.k8s.io/dl/v0.20.0/kind-linux-amd64 -o kind
sudo mv kind /usr/local/bin/ && sudo chmod +x /usr/local/bin/kind
curl -LO https://dl.k8s.io/release/stable.txt | xargs -I {} curl -LO https://dl.k8s.io/release/{}/bin/linux/amd64/kubectl
sudo mv kubectl /usr/local/bin/ && sudo chmod +x /usr/local/bin/kubectl
sudo apt-get install python3 python3-pip python3-venv
```

**Windows (WSL2)**: Follow Ubuntu instructions in WSL2 terminal.

### Verify Installation

```bash
docker --version
kind --version
kubectl version --client
python3 --version
```

## Step 1: Create Kind Cluster

```bash
# Create cluster with 3 nodes (1 control plane + 2 workers)
kind create cluster --config kind-config.yml --name living-cluster

# Verify cluster is running
kubectl cluster-info
kubectl get nodes
```

Expected output: 3 nodes (1 control-plane, 2 worker)

## Step 2: Deploy Monitoring Stack

```bash
# Add Prometheus Helm repo
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Create monitoring namespace
kubectl create namespace monitoring

# Install kube-prometheus-stack
helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --set prometheus.prometheusSpec.retention=7d \
  --set grafana.adminPassword=admin

# Verify deployment
kubectl get pods -n monitoring
```

Wait for all pods to be in **Running** state before proceeding.

## Step 3: Deploy nginx-vts Application

**3.1 Build Docker Image**

```bash
cd kubernetes-app-config/nginx-vts/
docker build -t nginx-vts:latest .
kind load docker-image nginx-vts:latest --name living-cluster
```

**3.2 Deploy to Kubernetes**

```bash
# Create application namespace
kubectl create namespace applications

# Deploy nginx-vts stack
kubectl apply -f kubernetes-app-config/nginx-vts/nginx-vts-stack.yaml

# Verify deployment
kubectl get pods -n applications
kubectl get svc -n applications
```

**3.3 Verify VTS Metrics Endpoint**

```bash
# Port forward to nginx
kubectl port-forward -n applications svc/nginx-vts 8080:80 &

# Check VTS metrics
curl http://localhost:8080/status/json | jq '.[] | keys' | head -20

# Generate test traffic
for i in {1..100}; do curl -s http://localhost:8080/ > /dev/null; done
```

Kill port forward: `fg` then `Ctrl+C`

**3.4 Verify Prometheus Metrics**

```bash
# Port forward to Prometheus
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090 &

# Open browser: http://localhost:9090
# Query: nginx_requests_total
# You should see metrics from nginx pods

# Kill port forward: fg then Ctrl+C
```

## Step 4: Deploy AURA Operator

**4.1 Build Docker Image**

```bash
docker build -t aura-operator:latest semantic-health-operator/
kind load docker-image aura-operator:latest --name living-cluster
```

**4.2 Deploy Operator**

```bash
# Create operator namespace
kubectl create namespace aura-system

# Deploy operator
kubectl apply -f kubernetes-app-config/aura-operator/aura-operator.yaml

# Verify deployment
kubectl get pods -n aura-system
kubectl logs -n aura-system -l app=aura-operator -f
```

Expected logs:
```
Connecting to Prometheus at http://prometheus:9090...
Monitoring pods with label: health-monitor=true
Starting AURA health monitoring loop...
```

Press `Ctrl+C` to stop logs.

## Step 5: Verify System Integration

```bash
# Check all namespaces are healthy
kubectl get pods --all-namespaces

# Check ServiceMonitors are discovered
kubectl get servicemonitor -A

# Port forward to Prometheus and check targets
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090 &
# Open http://localhost:9090/targets
# You should see: nginx-vts (green), aura-operator (green)
# Press Ctrl+C to stop port forward
```

## Port Forwarding - Access Dashboards

### Grafana Dashboard
```bash
# Terminal 1: Port forward
kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80 &

# Browser: http://localhost:3000
# Login: admin / admin

# Stop: fg then Ctrl+C
```

### Prometheus UI
```bash
# Terminal 2: Port forward
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090 &

# Browser: http://localhost:9090
# Useful queries:
#   - nginx_requests_total
#   - aura_pods_healed_total
#   - aura_operator_health

# Stop: fg then Ctrl+C
```

### nginx-vts Metrics Endpoint
```bash
# Terminal 3: Port forward
kubectl port-forward -n applications svc/nginx-vts 8080:80 &

# Raw metrics: http://localhost:8080/metrics (Prometheus format)
# VTS JSON: http://localhost:8080/status/json

# Stop: fg then Ctrl+C
```

### AURA Operator Metrics
```bash
# Terminal 4: Port forward
kubectl port-forward -n aura-system svc/aura-operator 8888:8888 &

# Operator metrics: http://localhost:8888/metrics
# Check: aura_pods_healed_total, aura_error_rate_violations

# Stop: fg then Ctrl+C
```

## Step 6: Import Grafana Dashboard Configuration

The project includes a pre-configured Grafana dashboard in `grafana.conf`.

### Option A: Manual Import via UI (Recommended)

1. Open Grafana: http://localhost:3000 (admin / admin)
2. Click **+ → Import dashboard**
3. Go to **Upload JSON file** tab
4. Select: `<PROJECT_HOME>/grafana.conf`
5. Click **Load** → **Import**
6. Choose Prometheus data source (from dropdown)
7. Dashboard is now available

### Option B: Future - ConfigMap Method

For production/automated deployments:
```bash
# Create ConfigMap from grafana.conf
kubectl create configmap grafana-dashboards \
  --from-file=grafana.conf \
  --namespace monitoring

# Mount in Grafana deployment (requires helm values update)
# This can be automated in future via GitOps
```

### Option C: Using Grafana API

```bash
# Get Grafana admin token
GRAFANA_TOKEN=$(kubectl get secret -n monitoring kube-prometheus-stack-grafana -o jsonpath='{.data.admin-password}' | base64 -d)

# Import dashboard via API (requires parsing grafana.conf to extract dashboard JSON)
curl -X POST http://localhost:3000/api/dashboards/db \
  -H "Authorization: Bearer ${GRAFANA_TOKEN}" \
  -H "Content-Type: application/json" \
  -d @<(jq '.dashboard' grafana.conf)
```

## Testing the Operator

### Generate HTTP Errors to Trigger Healing

```bash
# Generate requests to trigger error threshold
kubectl port-forward -n applications svc/nginx-vts 8080:80 &

# Generate errors (404, 500)
for i in {1..200}; do
  curl -s http://localhost:8080/nonexistent > /dev/null 2>&1
done

# Monitor operator logs
kubectl logs -n aura-system -l app=aura-operator -f

# Watch pod restart
kubectl get pods -n applications -w

# Stop port forward: fg then Ctrl+C
```

Expected behavior:
- Operator detects high error rate
- Operator logs show pod deletion
- Pod is deleted and immediately recreated
- New pod starts with 0 errors

### Check Metrics

```bash
# Query healing metrics from Prometheus
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090 &

# Open http://localhost:9090 and query:
# aura_pods_healed_total
# aura_error_rate_violations
# aura_operator_health

# Stop: fg then Ctrl+C
```

## Troubleshooting

### Pod Not Starting

```bash
# Check pod status
kubectl describe pod <pod-name> -n <namespace>

# Check logs
kubectl logs <pod-name> -n <namespace> --previous
```

### Operator Not Detecting Metrics

```bash
# Ensure pod has health-monitor=true label
kubectl get pods -n applications --show-labels

# Verify Prometheus can query metrics
kubectl exec -it prometheus-pod-name -n monitoring -c prometheus -- \
  curl http://localhost:9090/api/v1/query?query=nginx_requests_total
```

### Grafana Dashboard Not Loading

```bash
# Verify data source connection
# Grafana → Configuration → Data Sources → Prometheus
# Test connection should succeed

# Check if dashboard was imported correctly
kubectl logs -n monitoring -l app.kubernetes.io/name=grafana | grep -i dashboard
```

### Can't Generate Test Traffic

```bash
# Verify nginx is running
kubectl get pods -n applications

# Check nginx logs
kubectl logs -n applications -l app=nginx-vts

# Verify service endpoint
kubectl get endpoints -n applications nginx-vts
```

## Cleanup

```bash
# Delete deployments
kubectl delete -f kubernetes-app-config/nginx-vts/nginx-vts-stack.yaml
kubectl delete -f kubernetes-app-config/aura-operator/aura-operator.yaml

# Delete namespaces
kubectl delete namespace applications aura-system monitoring

# Delete Kind cluster
kind delete cluster --name living-cluster

# Remove Docker images (optional)
docker rmi nginx-vts:latest aura-operator:latest
```

## Verification Checklist

- [ ] Kind cluster created and healthy (3 nodes)
- [ ] Monitoring stack deployed (Prometheus, Grafana, operators)
- [ ] nginx-vts application running with health-monitor label
- [ ] Prometheus scraping nginx metrics (ServiceMonitor active)
- [ ] AURA operator deployed and healthy
- [ ] Operator logs showing health checks every 60 seconds
- [ ] Grafana dashboard imported and accessible
- [ ] Port forwards working for all services
- [ ] Test traffic generates metrics in Prometheus
- [ ] Pod restart triggered when error rate exceeds 50%

## File Locations

**Configuration Files**:
- Cluster: `kind-config.yml`
- nginx-vts: `kubernetes-app-config/nginx-vts/`
- Operator: `kubernetes-app-config/aura-operator/`
- Operator Source: `semantic-health-operator/`

**Grafana**:
- Config: `grafana.conf` (project root)
- Import to Grafana via UI (see Step 6)


## Next Steps

- Monitor dashboard trends in Grafana
- Test failure scenarios (disconnect network, kill pods)
- Review operator logs for healing actions
- Scale: Deploy multiple nginx-vts pods
- Customize: Adjust error threshold in `semantic_health_operator.py`
