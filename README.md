# The Living Cluster - AURA Operator

**AURA** is a self-healing Kubernetes operator that monitors nginx-based applications and automatically restarts pods exceeding HTTP error rate thresholds.

## Overview

The Living Cluster demonstrates advanced Kubernetes patterns: semantic health monitoring via HTTP error metrics, automatic pod remediation, and integrated Prometheus/Grafana observability.

### Core Flow

```
nginx-vts Application
    ↓ (metrics)
Prometheus Stack
    ↓ (queries)
AURA Operator (monitors, calculates error rates)
    ↓ (deletes unhealthy pods)
Kubernetes (recreates pods)
```

### Features

- Real-time HTTP error rate monitoring using nginx VTS module
- Automatic pod restart when error rates exceed threshold (50% by default)
- Prometheus metrics export for healing actions
- Grafana dashboards for visualization
- Local development with Kind (Kubernetes-in-Docker)

## Quick Start

### Prerequisites

- Docker & Kind
- kubectl
- Python 3.8+

### Project Structure

```
the_living_cluster/
├── README.md                          # This file
├── SETUP.md                           # Deployment guide
├── ARCHITECTURE.md                    # Design details
├── LICENSE                            # MIT License
├── kind-config.yml                    # Kind cluster config
├── grafana.conf                       # Grafana dashboard config
├── kubernetes-app-config/
│   ├── nginx-vts/                    # Application deployment
│   │   ├── nginx-vts-stack.yaml
│   │   ├── nginx.conf
│   │   ├── nginxConfigMap.yaml
│   │   ├── prometheus-service-monitor.yaml
│   │   └── Dockerfile
│   └── aura-operator/                # Operator deployment
│       ├── aura-operator.yaml
│       └── aura-service-monitor.yaml
├── semantic-health-operator/          # Operator source
│   ├── semantic_health_operator.py
│   ├── prometheus_metric.py
│   ├── Dockerfile
│   └── requirements.txt
└── docs/archived-configs/             # Reference configs
```

## Deployment

See [SETUP.md](SETUP.md) for complete step-by-step instructions.

Quick overview:
```bash
# 1. Create Kind cluster
kind create cluster --config kind-config.yml

# 2. Deploy monitoring stack (Prometheus + Grafana)
helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace

# 3. Build and deploy nginx-vts application
docker build -t nginx-vts:latest kubernetes-app-config/nginx-vts/
kind load docker-image nginx-vts:latest
kubectl apply -f kubernetes-app-config/nginx-vts/nginx-vts-stack.yaml

# 4. Build and deploy AURA operator
docker build -t aura-operator:latest semantic-health-operator/
kind load docker-image aura-operator:latest
kubectl apply -f kubernetes-app-config/aura-operator/aura-operator.yaml

# 5. Access dashboards (see port forwarding section in SETUP.md)
```

## Configuration

### Operator Settings (in semantic_health_operator.py)

- `PROMETHEUS_URL`: Prometheus endpoint (default: `http://prometheus:9090`)
- `ERROR_RATE_THRESHOLD`: Pod restart threshold (default: 0.5 = 50%)
- `CHECK_INTERVAL`: Health check frequency in seconds (default: 60)

### Monitor Pods

Add label to pod specs to enable monitoring:
```yaml
labels:
  health-monitor: "true"
```

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed design, component descriptions, and data flow.

## References

- [Kubernetes Operators](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Prometheus Operator](https://prometheus-operator.dev/)
- [nginx VTS Module](https://github.com/vozlt/nginx-module-vts)
- [Kind Documentation](https://kind.sigs.k8s.io/)

## License

MIT License - see [LICENSE](LICENSE) file
