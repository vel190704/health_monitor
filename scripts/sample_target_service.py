#!/usr/bin/env python3
"""Sample target service for testing the health monitor."""

from flask import Flask, jsonify
import time
import random

app = Flask(__name__)
failure_count = 0


@app.route('/health')
def health():
    """Health check endpoint with simulated occasional failures."""
    global failure_count
    failure_count += 1
    
    # Simulate occasional failures for testing (every 20th request fails)
    if failure_count % 20 == 0:
        return jsonify({'status': 'unhealthy', 'count': failure_count}), 500
    
    # Simulate variable latency
    time.sleep(random.uniform(0.05, 0.2))
    return jsonify({'status': 'healthy', 'count': failure_count}), 200


@app.route('/')
def root():
    """Root endpoint."""
    return jsonify({
        'message': 'Sample Target Service',
        'health_check_count': failure_count
    })


if __name__ == '__main__':
    print("Starting sample target service on http://localhost:8000")
    print("Health endpoint: http://localhost:8000/health")
    app.run(host='0.0.0.0', port=8000, debug=True)

