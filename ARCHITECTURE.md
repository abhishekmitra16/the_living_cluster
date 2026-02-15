# Architecture - AURA Operator

## System Components

```
┌──────────────────────────────────────┐
│  Kubernetes Cluster (Kind)           │
│                                      │
│  ┌────────────────────────────────┐  │
│  │  nginx-vts-stack Pod           │  │
│  │  ├─ nginx (VTS module)         │  │
│  │  └─ Prometheus exporter        │  │
│  │     (metrics endpoint :8888)   │  │
│  └──────────┬─────────────────────┘  │
│             │ (scrape :8888/metrics) │
│  ┌──────────▼─────────────────────┐  │
│  │  Prometheus Stack              │  │
│  │  ├─ Prometheus (DB)            │  │
│  │  ├─ Grafana (UI)               │  │
│  │  └─ kube-prometheus-stack      │  │
│  └──────────┬─────────────────────┘  │
│             │ (API queries)          │
│  ┌──────────▼─────────────────────┐  │
│  │  AURA Operator Pod             │  │
│  │  ├─ Health Monitor             │  │
│  │  ├─ Error Rate Calculator      │  │
│  │  └─ Pod Restarter              │  │
│  │     (queries Prometheus,       │  │
│  │      calculates error rates,   │  │
│  │      deletes unhealthy pods)   │  │
│  └────────────────────────────────┘  │
└──────────────────────────────────────┘
```

## Components

### 1. nginx-vts Application
- **Purpose**: The monitored application
- **Metrics**: HTTP requests, response times, error codes
- **Module**: nginx VTS (Virtual Host Traffic Status)
- **Exporter**: Sidecar container converts VTS JSON to Prometheus format
- **Endpoint**: `:8080/status/json` (VTS) → `:8888/metrics` (exporter)

### 2. Prometheus Stack
- **Prometheus**: Time-series database (15-second scrape interval, 30-day retention)
- **ServiceMonitor**: Kubernetes CRDs for dynamic target discovery
- **Grafana**: Visualization and dashboards
- **Stack**: kube-prometheus-stack operator manages everything

### 3. AURA Operator
- **Function**: Continuous monitoring and healing
- **Cycle**: Query Prometheus → Calculate error rates → Compare threshold → Delete unhealthy pods
- **RBAC**: Permissions to read pods/namespaces and delete pods
- **Metrics Export**: `aura_pods_healed_total`, `aura_error_rate_violations`, `aura_operator_health`

## Data Flow

```
1. nginx-vts pod serves requests
   ↓
2. Exporter sidecar reads VTS metrics (:8080/status/json)
   ↓
3. Prometheus ServiceMonitor discovers exporter (:8888/metrics)
   ↓
4. Prometheus scrapes and stores metrics
   ↓
5. AURA operator queries Prometheus for error rates
   ↓
6. Calculate: error_rate = 5xx_errors / total_requests
   ↓
7. IF error_rate > threshold THEN delete pod
   ↓
8. Kubernetes recreates pod (clean restart)
   ↓
9. New pod starts with 0 errors, cycle repeats
```

## Configuration

### Operator Configuration
Located in `semantic-health-operator/semantic_health_operator.py`:
- `PROMETHEUS_URL`: Prometheus API endpoint
- `ERROR_RATE_THRESHOLD`: Pod restart threshold (0.5 = 50%)
- `CHECK_INTERVAL`: Health check frequency (60 seconds)
- `NAMESPACE`: Kubernetes namespace to monitor
- `LABEL_SELECTOR`: Pod label filter (health-monitor=true)

### Pod Labeling
Add to pod specs to enable monitoring:
```yaml
labels:
  health-monitor: "true"
```

## Key Design Decisions

1. **Pull-based Monitoring**: Operator queries Prometheus instead of receiving alerts (centralized decision-making)
2. **HTTP Error Rate as Health**: 5xx errors indicate unhealthy pods (application-aware)
3. **Pod Deletion for Healing**: Clean restart via Kubernetes restart policy
4. **Single Operator Instance**: Current design (HA improvement: leader election)
5. **ServiceMonitor Pattern**: Native Kubernetes integration via CRDs

## RBAC Requirements

```yaml
ServiceAccount: aura-operator
Permissions:
  - pods: get, list, delete
  - namespaces: get, list
```

## Failure Scenarios & Recovery

| Scenario | Impact | Recovery |
|----------|--------|----------|
| Operator Down | No healing occurs | Pod auto-restarts |
| Prometheus Down | No metrics queries | Service restored |
| Network Partition | Healing halted | Network restored |
| Kubernetes API Down | Pod deletion fails | API node recovery |

## Monitoring the Operator

Access metrics via Prometheus queries:
- `aura_pods_healed_total`: Total pods restarted
- `aura_error_rate_violations`: Pods exceeding threshold
- `aura_operator_health`: Operator status (1=healthy, 0=failed)

ServiceMonitor: `kubernetes-app-config/aura-operator/aura-service-monitor.yaml`
