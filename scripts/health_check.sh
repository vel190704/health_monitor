#!/bin/bash
# Self-healing health check script for Docker containers
# Usage: ./health_check.sh <container_name> <max_retries> <timeout> <healthcheck_url>

set -euo pipefail

# Configuration
CONTAINER_NAME="${1:-}"
MAX_RETRIES="${2:-3}"
TIMEOUT="${3:-10}"
HEALTHCHECK_URL="${4:-http://localhost:8000/health}"
LOG_FILE="${HEALTH_MONITOR_LOG:-logs/health_monitor.log}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Ensure log directory exists
mkdir -p "$(dirname "$LOG_FILE")"

log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] [$level] $message" | tee -a "$LOG_FILE"
}

log_info() {
    log "INFO" "$@"
}

log_warn() {
    log "WARN" "$@"
}

log_error() {
    log "ERROR" "$@"
}

# Validate inputs
if [[ -z "$CONTAINER_NAME" ]]; then
    log_error "Container name is required"
    exit 1
fi

# Check if container exists
if ! docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    log_error "Container '$CONTAINER_NAME' not found"
    exit 1
fi

# Check if container is running
is_container_running() {
    docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"
}

# Check container health via Docker inspect
check_container_health_docker() {
    local health_status=$(docker inspect --format='{{.State.Health.Status}}' "$CONTAINER_NAME" 2>/dev/null || echo "none")
    if [[ "$health_status" == "healthy" ]]; then
        return 0
    elif [[ "$health_status" == "unhealthy" ]]; then
        return 1
    fi
    # If no healthcheck is configured, fall back to HTTP check
    return 2
}

# Check HTTP health endpoint
check_http_health() {
    local url="$1"
    local timeout="$2"
    
    local http_code=$(curl -s -o /dev/null -w "%{http_code}" --max-time "$timeout" "$url" 2>/dev/null || echo "000")
    
    if [[ "$http_code" -ge 200 && "$http_code" -lt 400 ]]; then
        return 0
    elif [[ "$http_code" -ge 500 ]]; then
        log_warn "HTTP 5xx error detected: $http_code"
        return 1
    else
        log_warn "HTTP error detected: $http_code"
        return 1
    fi
}

# Perform health check
# Returns 0 on success, 1 on failure
perform_health_check() {
    # First try Docker healthcheck
    check_container_health_docker
    local docker_status=$?
    
    if [[ $docker_status -eq 0 ]]; then
        return 0  # Healthy
    elif [[ $docker_status -eq 1 ]]; then
        return 1  # Unhealthy
    else
        # Fall back to HTTP check
        if check_http_health "$HEALTHCHECK_URL" "$TIMEOUT"; then
            return 0  # HTTP check passed
        else
            return 1  # HTTP check failed
        fi
    fi
}

# Restart container
restart_container() {
    log_warn "Restarting container: $CONTAINER_NAME"
    
    if docker restart "$CONTAINER_NAME" >/dev/null 2>&1; then
        log_info "Container '$CONTAINER_NAME' restarted successfully"
        
        # Wait a bit for container to start
        sleep 5
        
        # Verify container is running
        if is_container_running; then
            log_info "Container '$CONTAINER_NAME' is now running"
            return 0
        else
            log_error "Container '$CONTAINER_NAME' failed to start after restart"
            return 1
        fi
    else
        log_error "Failed to restart container '$CONTAINER_NAME'"
        return 1
    fi
}

# Main health check loop
main() {
    log_info "Starting health check for container: $CONTAINER_NAME"
    log_info "Configuration: max_retries=$MAX_RETRIES, timeout=${TIMEOUT}s, healthcheck_url=$HEALTHCHECK_URL"
    
    local failure_count=0
    local consecutive_failures=0
    local restart_count=0
    
    for ((i=1; i<=MAX_RETRIES; i++)); do
        log_info "Health check attempt $i/$MAX_RETRIES"
        
        # Check if container is running at all
        if ! is_container_running; then
            log_warn "Container '$CONTAINER_NAME' is not running"
            consecutive_failures=$((consecutive_failures + 1))
            failure_count=$((failure_count + 1))
        else
            # Perform health check
            if perform_health_check; then
                log_info "Health check passed for '$CONTAINER_NAME'"
                consecutive_failures=0
                exit 0
            else
                log_warn "Health check failed for '$CONTAINER_NAME' (attempt $i/$MAX_RETRIES)"
                consecutive_failures=$((consecutive_failures + 1))
                failure_count=$((failure_count + 1))
            fi
        fi
        
        # If we have enough consecutive failures, restart
        if [[ $consecutive_failures -ge $MAX_RETRIES ]]; then
            log_warn "Detected $consecutive_failures consecutive failures"
            
            if restart_container; then
                restart_count=$((restart_count + 1))
                log_info "Container restarted (count: $restart_count)"
                
                # Wait and check again
                sleep 10
                if perform_health_check; then
                    log_info "Health check passed after restart"
                    exit 0
                else
                    log_warn "Health check still failing after restart"
                fi
            else
                log_error "Failed to restart container"
                exit 1
            fi
        fi
        
        # Wait before next attempt
        if [[ $i -lt $MAX_RETRIES ]]; then
            sleep 5
        fi
    done
    
    # If we get here, all retries failed
    log_error "Health check failed after $MAX_RETRIES attempts for '$CONTAINER_NAME'"
    exit 1
}

# Run main function
main "$@"

