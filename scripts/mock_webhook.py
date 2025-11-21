#!/usr/bin/env python3
"""Simple mock webhook server for local testing."""

from flask import Flask, request, jsonify
import json

app = Flask(__name__)
received_alerts = []


@app.route('/webhook', methods=['POST'])
def webhook():
    """Receive webhook alerts."""
    data = request.get_json()
    received_alerts.append(data)
    print(f"\n{'='*60}")
    print(f"Received Alert: {json.dumps(data, indent=2)}")
    print(f"{'='*60}\n")
    return jsonify({'status': 'received', 'alert_id': len(received_alerts)}), 200


@app.route('/alerts', methods=['GET'])
def get_alerts():
    """Get all received alerts."""
    return jsonify({
        'alerts': received_alerts,
        'count': len(received_alerts)
    })


@app.route('/alerts/clear', methods=['POST'])
def clear_alerts():
    """Clear all received alerts."""
    global received_alerts
    count = len(received_alerts)
    received_alerts = []
    return jsonify({'cleared': count})


@app.route('/')
def root():
    """Root endpoint."""
    return jsonify({
        'message': 'Mock Webhook Server',
        'alerts_received': len(received_alerts),
        'endpoints': {
            'POST /webhook': 'Receive alerts',
            'GET /alerts': 'List all received alerts',
            'POST /alerts/clear': 'Clear all alerts'
        }
    })


if __name__ == '__main__':
    print("Starting mock webhook server on http://localhost:8080")
    print("Endpoints:")
    print("  POST http://localhost:8080/webhook - Receive alerts")
    print("  GET  http://localhost:8080/alerts - List alerts")
    print("  POST http://localhost:8080/alerts/clear - Clear alerts")
    app.run(host='0.0.0.0', port=8080, debug=True)

