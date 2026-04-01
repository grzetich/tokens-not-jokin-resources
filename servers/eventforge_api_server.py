"""
Mock EventForge API Server
============================

A working API server for testing documentation formats.
This API is NOT in any LLM training data (it's brand new).

Run: python eventforge_api_server.py
Test: curl http://localhost:3001/v2/events
"""

from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import json
import uuid
import hmac
import hashlib

app = Flask(__name__)

# In-memory storage
events = {}
ticket_tiers = {}
attendees = {}
webhooks = {}
idempotency_keys = {}

# Valid API key for testing
VALID_API_KEY = "ef_test_key_67890"

VALID_CATEGORIES = ["conference", "workshop", "meetup", "concert", "sports"]
VALID_WEBHOOK_EVENTS = [
    "event.published",
    "attendee.registered",
    "attendee.checked_in",
    "ticket.refunded",
]
VALID_METRICS = ["registrations", "revenue", "check_ins", "page_views"]
VALID_PERIODS = ["hourly", "daily", "weekly"]
VALID_REFUND_REASONS = ["duplicate", "event_change", "customer_request", "other"]


def require_auth():
    """Check Authorization header"""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return jsonify({'error': 'Missing Authorization header'}), 401

    token = auth_header.replace('Bearer ', '')
    if token != VALID_API_KEY:
        return jsonify({'error': 'Invalid API key'}), 401

    return None


@app.route('/v2/events', methods=['POST'])
def create_event():
    """Create a new event"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    # Check idempotency
    idempotency_key = request.headers.get('Idempotency-Key')
    if idempotency_key:
        if idempotency_key in idempotency_keys:
            return jsonify({'error': 'Duplicate request', 'original_event_id': idempotency_keys[idempotency_key]}), 409

    data = request.json

    # Validation
    if not data.get('name'):
        return jsonify({'error': 'name is required'}), 422
    if not data.get('category'):
        return jsonify({'error': 'category is required'}), 422
    if data['category'] not in VALID_CATEGORIES:
        return jsonify({'error': f'category must be one of: {", ".join(VALID_CATEGORIES)}'}), 422

    venue = data.get('venue')
    if not venue or not isinstance(venue, dict):
        return jsonify({'error': 'venue object is required'}), 422
    if not venue.get('name'):
        return jsonify({'error': 'venue.name is required'}), 422

    address = venue.get('address')
    if not address or not isinstance(address, dict):
        return jsonify({'error': 'venue.address object is required'}), 422
    if not address.get('city'):
        return jsonify({'error': 'venue.address.city is required'}), 422
    if not address.get('country'):
        return jsonify({'error': 'venue.address.country is required'}), 422

    if not venue.get('capacity'):
        return jsonify({'error': 'venue.capacity is required'}), 422

    if not data.get('starts_at'):
        return jsonify({'error': 'starts_at is required'}), 422
    if not data.get('ends_at'):
        return jsonify({'error': 'ends_at is required'}), 422
    if not data.get('timezone'):
        return jsonify({'error': 'timezone is required'}), 422

    # Create event
    event_id = str(uuid.uuid4())[:8]
    event = {
        'event_id': event_id,
        'name': data['name'],
        'category': data['category'],
        'venue': venue,
        'starts_at': data['starts_at'],
        'ends_at': data['ends_at'],
        'timezone': data['timezone'],
        'status': 'draft',
        'created_at': datetime.now().isoformat(),
    }

    events[event_id] = event
    ticket_tiers[event_id] = []
    attendees[event_id] = {}

    if idempotency_key:
        idempotency_keys[idempotency_key] = event_id

    return jsonify({
        'event_id': event_id,
        'name': event['name'],
        'status': event['status'],
        'created_at': event['created_at'],
    }), 201


@app.route('/v2/events/<event_id>/ticket-tiers', methods=['POST'])
def add_ticket_tiers(event_id):
    """Add ticket tiers to an event"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    # Check event exists
    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    # Check event is in draft
    if events[event_id]['status'] != 'draft':
        return jsonify({'error': 'Ticket tiers can only be added to draft events'}), 400

    data = request.json

    if not data.get('tiers') or not isinstance(data['tiers'], list):
        return jsonify({'error': 'tiers array is required'}), 422

    created_tiers = []
    for tier_data in data['tiers']:
        if not tier_data.get('name'):
            return jsonify({'error': 'tier name is required'}), 422
        if tier_data.get('price_cents') is None:
            return jsonify({'error': 'tier price_cents is required'}), 422
        if not tier_data.get('currency'):
            return jsonify({'error': 'tier currency is required'}), 422
        if not tier_data.get('quantity'):
            return jsonify({'error': 'tier quantity is required'}), 422

        tier_id = str(uuid.uuid4())[:8]
        tier = {
            'tier_id': tier_id,
            'event_id': event_id,
            'name': tier_data['name'],
            'price_cents': tier_data['price_cents'],
            'currency': tier_data['currency'],
            'quantity': tier_data['quantity'],
            'sold': 0,
            'created_at': datetime.now().isoformat(),
        }
        ticket_tiers[event_id].append(tier)
        created_tiers.append(tier)

    return jsonify(created_tiers), 201


@app.route('/v2/events/<event_id>/attendees', methods=['GET'])
def list_attendees(event_id):
    """List attendees with cursor pagination"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    # Parse query parameters
    cursor = request.args.get('cursor')
    limit = request.args.get('limit', 50, type=int)
    status_filter = request.args.get('status')
    tier_id_filter = request.args.get('tier_id')
    sort = request.args.get('sort', 'registered_at')
    order = request.args.get('order', 'desc')

    if limit < 1:
        limit = 1
    if limit > 100:
        limit = 100

    # Get all attendees for this event
    all_attendees = list(attendees.get(event_id, {}).values())

    # Apply filters
    if status_filter:
        all_attendees = [a for a in all_attendees if a.get('status') == status_filter]
    if tier_id_filter:
        all_attendees = [a for a in all_attendees if a.get('tier_id') == tier_id_filter]

    # Sort
    reverse = order == 'desc'
    all_attendees.sort(key=lambda a: a.get(sort, ''), reverse=reverse)

    total_count = len(all_attendees)

    # Cursor-based pagination
    start_index = 0
    if cursor:
        for i, a in enumerate(all_attendees):
            if a['attendee_id'] == cursor:
                start_index = i + 1
                break

    page = all_attendees[start_index:start_index + limit]
    has_more = (start_index + limit) < total_count
    next_cursor = page[-1]['attendee_id'] if has_more and page else None

    return jsonify({
        'attendees': page,
        'pagination': {
            'cursor': next_cursor,
            'has_more': has_more,
            'total_count': total_count,
        },
    }), 200


@app.route('/v2/events/<event_id>/attendees', methods=['POST'])
def register_attendee(event_id):
    """Register an attendee for an event"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    data = request.json

    if not data.get('name'):
        return jsonify({'error': 'name is required'}), 422
    if not data.get('email'):
        return jsonify({'error': 'email is required'}), 422
    if not data.get('tier_id'):
        return jsonify({'error': 'tier_id is required'}), 422

    # Check for duplicate email + tier
    for existing in attendees.get(event_id, {}).values():
        if existing['email'] == data['email'] and existing['tier_id'] == data['tier_id']:
            return jsonify({'error': 'Attendee already registered for this tier'}), 409

    # Find the tier to get price
    tier = None
    for t in ticket_tiers.get(event_id, []):
        if t['tier_id'] == data['tier_id']:
            tier = t
            break

    if not tier:
        return jsonify({'error': 'Ticket tier not found'}), 404

    attendee_id = str(uuid.uuid4())[:8]
    ticket_number = f"TKT-{str(uuid.uuid4())[:12].upper()}"

    amount_charged = tier['price_cents']
    if data.get('promo_code'):
        # Mock: any promo code gives 20% off
        amount_charged = int(amount_charged * 0.8)

    attendee = {
        'attendee_id': attendee_id,
        'event_id': event_id,
        'name': data['name'],
        'email': data['email'],
        'tier_id': data['tier_id'],
        'ticket_number': ticket_number,
        'amount_charged_cents': amount_charged,
        'promo_code': data.get('promo_code'),
        'custom_fields': data.get('custom_fields', {}),
        'status': 'registered',
        'registered_at': datetime.now().isoformat(),
    }

    attendees[event_id][attendee_id] = attendee
    tier['sold'] += 1

    return jsonify({
        'attendee_id': attendee_id,
        'ticket_number': ticket_number,
        'tier': {
            'tier_id': tier['tier_id'],
            'name': tier['name'],
        },
        'amount_charged_cents': amount_charged,
        'confirmation_url': f"https://eventforge.example.com/confirm/{ticket_number}",
    }), 201


@app.route('/v2/webhooks', methods=['POST'])
def configure_webhook():
    """Configure a webhook endpoint"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    data = request.json

    if not data.get('url'):
        return jsonify({'error': 'url is required'}), 422
    if not data['url'].startswith('https://'):
        return jsonify({'error': 'url must use HTTPS'}), 422
    if not data.get('events') or not isinstance(data['events'], list):
        return jsonify({'error': 'events array is required'}), 422

    for event_type in data['events']:
        if event_type not in VALID_WEBHOOK_EVENTS:
            return jsonify({'error': f'Invalid event type: {event_type}. Must be one of: {", ".join(VALID_WEBHOOK_EVENTS)}'}), 422

    webhook_id = str(uuid.uuid4())[:8]
    secret = f"whsec_{uuid.uuid4().hex}"

    webhook = {
        'webhook_id': webhook_id,
        'url': data['url'],
        'events': data['events'],
        'secret': secret,
        'created_at': datetime.now().isoformat(),
    }

    webhooks[webhook_id] = webhook

    return jsonify(webhook), 201


@app.route('/v2/events/<event_id>/analytics', methods=['GET'])
def get_event_analytics(event_id):
    """Get event analytics"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    metric = request.args.get('metric')
    if not metric:
        return jsonify({'error': 'metric query parameter is required'}), 422
    if metric not in VALID_METRICS:
        return jsonify({'error': f'metric must be one of: {", ".join(VALID_METRICS)}'}), 422

    period = request.args.get('period', 'daily')
    if period not in VALID_PERIODS:
        return jsonify({'error': f'period must be one of: {", ".join(VALID_PERIODS)}'}), 422

    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    # Generate mock data points
    data_points = []
    base_date = datetime.now() - timedelta(days=7)
    for i in range(7):
        point_date = base_date + timedelta(days=i)
        value = 10 + (i * 5) + (i % 3 * 2)  # deterministic mock data
        data_points.append({
            'timestamp': point_date.strftime('%Y-%m-%dT00:00:00'),
            'value': value,
        })

    return jsonify({
        'event_id': event_id,
        'metric': metric,
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
        'data_points': data_points,
    }), 200


@app.route('/v2/events/<event_id>/status', methods=['PATCH'])
def update_event_status(event_id):
    """Update event status"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    data = request.json
    event = events[event_id]

    if not data.get('status'):
        return jsonify({'error': 'status is required'}), 422

    new_status = data['status']
    current_status = event['status']

    # Validate transitions
    valid_transitions = {
        'draft': ['published', 'cancelled'],
        'published': ['cancelled'],
    }

    allowed = valid_transitions.get(current_status, [])
    if new_status not in allowed:
        return jsonify({
            'error': f'Cannot transition from {current_status} to {new_status}',
            'allowed_transitions': allowed,
        }), 422

    # Draft -> published requires at least one ticket tier
    if current_status == 'draft' and new_status == 'published':
        if not ticket_tiers.get(event_id):
            return jsonify({'error': 'Cannot publish event without ticket tiers'}), 422

    # Cancellation requires a reason
    if new_status == 'cancelled':
        if not data.get('cancellation_reason'):
            return jsonify({'error': 'cancellation_reason is required when cancelling'}), 422

    event['status'] = new_status
    if new_status == 'cancelled':
        event['cancellation_reason'] = data['cancellation_reason']

    return jsonify({
        'event_id': event_id,
        'status': new_status,
        'updated_at': datetime.now().isoformat(),
    }), 200


@app.route('/v2/events/<event_id>/attendees/<attendee_id>/transfer', methods=['POST'])
def transfer_ticket(event_id, attendee_id):
    """Transfer a ticket to a new attendee"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    event_attendees = attendees.get(event_id, {})
    if attendee_id not in event_attendees:
        return jsonify({'error': 'Attendee not found'}), 404

    data = request.json
    new_attendee_data = data.get('new_attendee')

    if not new_attendee_data or not isinstance(new_attendee_data, dict):
        return jsonify({'error': 'new_attendee object is required'}), 422
    if not new_attendee_data.get('name'):
        return jsonify({'error': 'new_attendee.name is required'}), 422
    if not new_attendee_data.get('email'):
        return jsonify({'error': 'new_attendee.email is required'}), 422

    original = event_attendees[attendee_id]
    notify_original = data.get('notify_original', True)

    # Create new attendee
    new_attendee_id = str(uuid.uuid4())[:8]
    new_ticket_number = f"TKT-{str(uuid.uuid4())[:12].upper()}"

    new_attendee = {
        'attendee_id': new_attendee_id,
        'event_id': event_id,
        'name': new_attendee_data['name'],
        'email': new_attendee_data['email'],
        'tier_id': original['tier_id'],
        'ticket_number': new_ticket_number,
        'amount_charged_cents': 0,
        'status': 'registered',
        'transferred_from': attendee_id,
        'registered_at': datetime.now().isoformat(),
    }

    # Update original attendee
    original['status'] = 'transferred'
    original['transferred_to'] = new_attendee_id

    event_attendees[new_attendee_id] = new_attendee

    return jsonify({
        'new_attendee_id': new_attendee_id,
        'new_ticket_number': new_ticket_number,
        'original_attendee_id': attendee_id,
        'notify_original': notify_original,
    }), 200


@app.route('/v2/events/<event_id>/attendees/<attendee_id>/refund', methods=['POST'])
def refund_ticket(event_id, attendee_id):
    """Process a ticket refund"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    if event_id not in events:
        return jsonify({'error': 'Event not found'}), 404

    event_attendees = attendees.get(event_id, {})
    if attendee_id not in event_attendees:
        return jsonify({'error': 'Attendee not found'}), 404

    data = request.json
    attendee = event_attendees[attendee_id]

    if not data.get('type'):
        return jsonify({'error': 'type is required (full or partial)'}), 422
    if data['type'] not in ['full', 'partial']:
        return jsonify({'error': 'type must be full or partial'}), 422

    if not data.get('reason'):
        return jsonify({'error': 'reason is required'}), 422
    if data['reason'] not in VALID_REFUND_REASONS:
        return jsonify({'error': f'reason must be one of: {", ".join(VALID_REFUND_REASONS)}'}), 422

    if data['reason'] == 'other' and not data.get('reason_details'):
        return jsonify({'error': 'reason_details is required when reason is other'}), 422

    if data['type'] == 'partial':
        if not data.get('amount_cents'):
            return jsonify({'error': 'amount_cents is required for partial refund'}), 422
        if data['amount_cents'] > attendee['amount_charged_cents']:
            return jsonify({'error': 'Refund amount exceeds original charge'}), 422
        amount_refunded = data['amount_cents']
    else:
        amount_refunded = attendee['amount_charged_cents']

    refund_id = str(uuid.uuid4())[:8]
    attendee['status'] = 'cancelled'

    return jsonify({
        'refund_id': refund_id,
        'attendee_id': attendee_id,
        'type': data['type'],
        'amount_refunded_cents': amount_refunded,
        'reason': data['reason'],
        'attendee_status': 'cancelled',
        'created_at': datetime.now().isoformat(),
    }), 200


@app.route('/v2/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'api': 'EventForge',
        'version': '2.0',
        'timestamp': datetime.now().isoformat(),
    }), 200


@app.route('/')
def index():
    """API info page"""
    return jsonify({
        'api': 'EventForge API',
        'version': '2.0',
        'documentation': '/docs',
        'health': '/v2/health',
        'base_url': 'http://localhost:3001/v2',
        'authentication': {
            'type': 'Bearer token',
            'test_key': VALID_API_KEY,
        },
        'endpoints': [
            'POST /v2/events',
            'POST /v2/events/{event_id}/ticket-tiers',
            'GET /v2/events/{event_id}/attendees',
            'POST /v2/events/{event_id}/attendees',
            'POST /v2/webhooks',
            'GET /v2/events/{event_id}/analytics',
            'PATCH /v2/events/{event_id}/status',
            'POST /v2/events/{event_id}/attendees/{attendee_id}/transfer',
            'POST /v2/events/{event_id}/attendees/{attendee_id}/refund',
        ],
    })


if __name__ == '__main__':
    print("=" * 70)
    print("EVENTFORGE API SERVER")
    print("=" * 70)
    print("\nMock API for testing documentation formats")
    print("This API is NOT in any LLM training data\n")
    print("Base URL: http://localhost:3001/v2")
    print(f"Test API Key: {VALID_API_KEY}\n")
    print("Example request:")
    print(f'  curl -H "Authorization: Bearer {VALID_API_KEY}" \\')
    print('       http://localhost:3001/v2/health')
    print("\n" + "=" * 70)

    app.run(debug=True, host='0.0.0.0', port=3001)
