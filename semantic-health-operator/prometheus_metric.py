from prometheus_client import Counter, start_http_server
import threading

# Custom metric
AURA_HEALING_ACTIONS_TOTAL = Counter(
    "aura_healing_actions_total",
    "Total number of healing actions performed by the AURA operator",
    ["namespace", "deployment", "reason"],  # Labels for context
)


# Starting a metrics HTTP server on port 8000 in a separate thread
def start_metrics_server():
    start_http_server(8000)


metrics_on = threading.Thread(target=start_metrics_server, daemon=True)
