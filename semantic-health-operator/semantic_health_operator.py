#!/usr/bin/env python3
"""
AURA Semantic Health Operator
Monitors application metrics and performs healing actions.
"""

import time
import logging
import sys
from os import getenv
from kubernetes import client, config, watch
from prometheus_api_client import PrometheusConnect
from prometheus_metric import metrics_on, AURA_HEALING_ACTIONS_TOTAL

# === Configuration ===
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('aura-health-operator')

# Prometheus connection - uses the service DNS name inside the cluster
PROMETHEUS_URL = "http://prometheus-kube-prometheus-prometheus:9090"
# To test locally use: "http://localhost:9090"

# Healing thresholds 
ERROR_RATE_THRESHOLD = float(getenv("ERROR_RATE_THRESHOLD", 0.1))   # Default: 10% error rate triggers healing
CHECK_INTERVAL = int(getenv("CHECK_INTERVAL", 60))                  # Default: Check every 60 seconds

# === Initialize Clients ===
try:
    try:
        # First, try to load in-cluster config (when running inside a pod)
        config.load_incluster_config()
        logger.info("Loaded in-cluster Kubernetes configuration")
    except config.ConfigException:
        # Fall back to kubeconfig file (for local development)
        logger.info("In-cluster config not found, trying kubeconfig...")
        config.load_kube_config()
        logger.info("Loaded Kubernetes configuration from kubeconfig")
    
    core_v1 = client.CoreV1Api()
    logger.info("Kubernetes client initialized")
except Exception as e:
    logger.error(f"Failed to initialize Kubernetes client: {e}")
    sys.exit(1)

try:
    prom = PrometheusConnect(url=PROMETHEUS_URL, disable_ssl=True)
    logger.info(f"Connected to Prometheus at {PROMETHEUS_URL}")
except Exception as e:
    logger.error(f"Failed to connect to Prometheus: {e}")
    sys.exit(1)

class SemanticHealthOperator:
    def __init__(self):
        self.healing_actions_taken = 0
        
    def get_app_pods(self):
        """Get all pods for the nginx-vts-app"""
        try:
            pods = core_v1.list_namespaced_pod(
                namespace="default",
                label_selector="app=nginx-vts-app"
            )
            return pods.items
        except Exception as e:
            logger.error(f"Error fetching pods: {e}")
            return []
    
    def calculate_error_rate(self, pod_name):
        """
        Calculates the HTTP error rate for a specific pod.
        Uses nginx_http_requests_total metric from nginx-prometheus-exporter.
        """
        # # Query for 5xx errors (server errors) for this pod
        # error_query = f'sum(rate(nginx_http_requests_total{{pod="{pod_name}", status=~"5.."}}[2m]))'
        # # Query for all requests for this pod
        # total_query = f'sum(rate(nginx_http_requests_total{{pod="{pod_name}"}}[2m]))'

        error_query = f'sum(rate(nginx_server_requests{{pod="{pod_name}", code=~"4xx"}}[2m]))'
        total_query = f'sum(rate(nginx_server_requests{{pod="{pod_name}"}}[2m]))'
        
        try:
            error_result = prom.custom_query(error_query)
            total_result = prom.custom_query(total_query)
            
            if not error_result or not total_result:
                return 0.0
            
            error_value = float(error_result[0]['value'][1])
            total_value = float(total_result[0]['value'][1])
            
            if total_value > 0:
                return error_value / total_value
            return 0.0
                
        except Exception as e:
            logger.error(f"Error querying Prometheus for pod {pod_name}: {e}")
            return 0.0
    
    def restart_pod(self, pod_name, namespace="default", reason="high_error_rate"):
        """Safely restart a problematic pod"""
        try:
            logger.warning(f"🔄 Initiating healing: Restarting pod {pod_name}")
            
            # Delete the pod (the Deployment will recreate it)
            core_v1.delete_namespaced_pod(
                name=pod_name,
                namespace=namespace,
                body=client.V1DeleteOptions(
                    grace_period_seconds=30
                )
            )

            AURA_HEALING_ACTIONS_TOTAL.labels(
                namespace=namespace,
                deployment="nginx-vts-app",
                reason=reason
            ).inc()
            
            logger.info(f"✅ Recorded healing action for pod {pod_name}")            
            
            self.healing_actions_taken += 1
            logger.info(f"✅ Successfully restarted pod {pod_name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to restart pod {pod_name}: {e}")
            return False
    
    def check_and_heal(self):
        """Main checking logic"""
        logger.info("🔍 Starting semantic health check...")
        
        pods = self.get_app_pods()
        if not pods:
            logger.warning("No pods found for nginx-vts-app")
            return
        
        for pod in pods:
            pod_name = pod.metadata.name
            pod_status = pod.status.phase
            
            # Skip pods that aren't running
            if pod_status != "Running":
                logger.info(f"Pod {pod_name} is in {pod_status} state, skipping")
                continue
            
            # Get semantic health metric: Error rate
            error_rate = self.calculate_error_rate(pod_name)
            logger.info(f"Pod {pod_name} - Error rate: {error_rate:.2%}")
            
            # Decision Logic
            if error_rate > ERROR_RATE_THRESHOLD:
                logger.warning(f"🚨 Pod {pod_name} has high error rate ({error_rate:.2%} > {ERROR_RATE_THRESHOLD:.0%})")
                self.restart_pod(pod_name)
            else:
                logger.info(f"✅ Pod {pod_name} is semantically healthy")
    
    def run_continuous_monitoring(self):
        """Main loop"""
        logger.info(f"🚀 AURA Semantic Health Operator starting")
        logger.info(f"📊 Config: Error threshold={ERROR_RATE_THRESHOLD:.0%}, Check interval={CHECK_INTERVAL}s")
        
        try:
            while True:
                self.check_and_heal()
                logger.info(f"💤 Sleeping for {CHECK_INTERVAL} seconds...")
                time.sleep(CHECK_INTERVAL)
                
        except KeyboardInterrupt:
            logger.info("👋 Operator stopped by user")
        except Exception as e:
            logger.error(f"💥 Operator crashed: {e}")
            raise

if __name__ == "__main__":
    metrics_on.start()
    operator = SemanticHealthOperator()
    operator.run_continuous_monitoring()