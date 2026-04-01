# EventForge API Documentation

Version 2.0 | Base URL: `https://api.eventforge.example.com/v2`

## Authentication

### API Requests
All endpoints require a Bearer token in the Authorization header:

```
Authorization: Bearer YOUR_API_KEY
```

### Webhook Verification
Incoming webhooks include an HMAC-SHA256 signature in the `X-EventForge-Signature` header. Verify by computing `HMAC-SHA256(webhook_secret, raw_request_body)` and comparing with the header value.

## Endpoints

### Create Event

Create a new event in draft status.

**Endpoint:** `POST /events`

**Headers:**
- `Authorization: Bearer YOUR_API_KEY` (required)
- `Content-Type: application/json` (required)
- `Idempotency-Key: unique-string` (optional, prevents duplicate creation)

**Request Body:**
```json
{
  "name": "TechConf 2026",
  "description": "Annual technology conference",
  "category": "conference",
  "venue": {
    "name": "Convention Center",
    "address": {
      "street": "123 Main St",
      "city": "Austin",
      "state": "TX",
      "country": "US",
      "postal_code": "78701"
    },
    "capacity": 500
  },
  "starts_at": "2026-06-15T09:00:00Z",
  "ends_at": "2026-06-17T18:00:00Z",
  "timezone": "America/Chicago",
  "tags": ["tech", "ai", "networking"],
  "metadata": {"internal_id": "TC-2026"}
}
```

**Required fields:** `name`, `category` (conference|workshop|meetup|concert|sports), `venue` (with nested `address` containing `city` and `country`, and `capacity`), `starts_at`, `ends_at`, `timezone`

**Responses:**

**201 Created**
```json
{
  "event_id": "evt_abc123",
  "name": "TechConf 2026",
  "status": "draft",
  "created_at": "2026-02-15T10:00:00Z"
}
```

**401 Unauthorized** - Invalid or missing API key
**409 Conflict** - Idempotency key already used with different request body
**422 Validation Failed** - Missing required fields or invalid category

**Example:**
```bash
curl -X POST https://api.eventforge.example.com/v2/events \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: create-techconf-2026" \
  -d '{
    "name": "TechConf 2026",
    "category": "conference",
    "venue": {
      "name": "Convention Center",
      "address": {"city": "Austin", "country": "US"},
      "capacity": 500
    },
    "starts_at": "2026-06-15T09:00:00Z",
    "ends_at": "2026-06-17T18:00:00Z",
    "timezone": "America/Chicago"
  }'
```

---

### Add Ticket Tiers

Add one or more ticket tiers to a draft event. Each tier can have pricing rules and custom registration fields.

**Endpoint:** `POST /events/{event_id}/ticket-tiers`

**Path Parameters:**
- `event_id` (string, required) - Event identifier

**Request Body:**
```json
{
  "tiers": [
    {
      "name": "Early Bird",
      "price_cents": 9900,
      "currency": "USD",
      "quantity": 100,
      "sale_starts": "2026-03-01T00:00:00Z",
      "sale_ends": "2026-04-30T23:59:59Z",
      "pricing_rules": [
        {
          "type": "group",
          "discount_percent": 15,
          "min_quantity": 5
        },
        {
          "type": "promo_code",
          "code": "SPEAKER20",
          "discount_percent": 20,
          "max_uses": 50
        }
      ],
      "custom_fields": [
        {"label": "Company", "type": "text", "required": true},
        {"label": "Dietary Preference", "type": "select", "required": false, "options": ["None", "Vegetarian", "Vegan", "Gluten-free"]}
      ]
    },
    {
      "name": "General Admission",
      "price_cents": 14900,
      "currency": "USD",
      "quantity": 400
    }
  ]
}
```

**Required per tier:** `name`, `price_cents` (int, cents), `currency` (ISO 4217), `quantity` (int)

**Pricing rule types:**
- `early_bird`: requires `discount_percent` (1-99)
- `group`: requires `discount_percent` and `min_quantity`
- `promo_code`: requires `code`, optional `discount_percent` and `max_uses`

**Custom field types:** `text`, `email`, `phone`, `select` (requires `options` array), `checkbox`

**Responses:**

**201 Created**
```json
[
  {"tier_id": "tier_abc123", "name": "Early Bird", "available": 100},
  {"tier_id": "tier_def456", "name": "General Admission", "available": 400}
]
```

**400 Bad Request** - Event is not in draft status
**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event not found
**422 Validation Failed** - Invalid pricing rules or custom field definitions

---

### List Attendees

Retrieve attendees for an event with cursor-based pagination.

**Endpoint:** `GET /events/{event_id}/attendees`

**Path Parameters:**
- `event_id` (string, required) - Event identifier

**Query Parameters:**
- `cursor` (string, optional) - Pagination cursor from previous response
- `limit` (integer, optional) - Results per page, 1-100 (default: 50)
- `status` (string, optional) - Filter: `registered`, `checked_in`, or `cancelled`
- `tier_id` (string, optional) - Filter by specific ticket tier
- `sort` (string, optional) - Sort by: `registered_at` or `name` (default: `registered_at`)
- `order` (string, optional) - `asc` or `desc` (default: `desc`)

**Responses:**

**200 OK**
```json
{
  "attendees": [
    {
      "attendee_id": "att_xyz789",
      "name": "Jane Developer",
      "email": "jane@example.com",
      "tier": {"tier_id": "tier_abc123", "name": "Early Bird"},
      "status": "registered",
      "registered_at": "2026-03-10T14:30:00Z",
      "custom_field_values": {"Company": "Acme Corp", "Dietary Preference": "Vegetarian"}
    }
  ],
  "pagination": {
    "cursor": "eyJpZCI6ImF0dF94eXo3ODkifQ==",
    "has_more": true,
    "total_count": 247
  }
}
```

**Pagination:** Use `pagination.cursor` from the response as the `cursor` query parameter in the next request. Continue until `pagination.has_more` is `false`.

**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event not found

**Example (with pagination):**
```bash
# First page
curl "https://api.eventforge.example.com/v2/events/evt_abc123/attendees?limit=50&status=registered" \
  -H "Authorization: Bearer YOUR_API_KEY"

# Next page using cursor
curl "https://api.eventforge.example.com/v2/events/evt_abc123/attendees?limit=50&cursor=eyJpZCI6ImF0dF94eXo3ODkifQ==" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

---

### Register Attendee

Register a new attendee for an event.

**Endpoint:** `POST /events/{event_id}/attendees`

**Headers:**
- `Idempotency-Key: unique-string` (recommended, prevents duplicate registrations)

**Path Parameters:**
- `event_id` (string, required) - Event identifier

**Request Body:**
```json
{
  "name": "Jane Developer",
  "email": "jane@example.com",
  "tier_id": "tier_abc123",
  "promo_code": "SPEAKER20",
  "custom_fields": {"Company": "Acme Corp", "Dietary Preference": "Vegetarian"},
  "notification_preferences": {
    "email_updates": true,
    "sms_updates": true,
    "phone": "+1-555-0123"
  }
}
```

**Required fields:** `name`, `email`, `tier_id`
**Note:** `phone` is required when `sms_updates` is `true`

**Responses:**

**201 Created**
```json
{
  "attendee_id": "att_xyz789",
  "ticket_number": "TKT-2026-00247",
  "tier": "Early Bird",
  "amount_charged_cents": 7920,
  "confirmation_url": "https://eventforge.example.com/tickets/TKT-2026-00247"
}
```

**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event or tier not found
**409 Conflict** - Idempotency conflict or email already registered for this tier
**422 Validation Failed** - Custom fields don't match tier requirements, or phone missing when sms_updates is true

---

### Configure Webhook

Set up a webhook endpoint to receive event notifications.

**Endpoint:** `POST /webhooks`

**Request Body:**
```json
{
  "url": "https://your-server.com/webhooks/eventforge",
  "events": ["event.published", "attendee.registered", "attendee.checked_in", "ticket.refunded"],
  "secret": "your-webhook-secret",
  "active": true
}
```

**Required fields:** `url` (must be HTTPS), `events` (array of event type strings)

**Available event types:** `event.published`, `attendee.registered`, `attendee.checked_in`, `ticket.refunded`

**Responses:**

**201 Created**
```json
{
  "webhook_id": "wh_abc123",
  "url": "https://your-server.com/webhooks/eventforge",
  "events": ["event.published", "attendee.registered", "attendee.checked_in", "ticket.refunded"],
  "secret": "your-webhook-secret",
  "created_at": "2026-02-15T10:00:00Z"
}
```

**Note:** The `secret` field is only returned in the creation response. Store it securely.

**401 Unauthorized** - Invalid or missing API key
**422 Validation Failed** - URL must be HTTPS, or invalid event types

---

### Verify Webhook Signature

When receiving webhooks, verify the signature to ensure authenticity.

**Process:**
1. Get the raw request body (do not parse JSON first)
2. Get the `X-EventForge-Signature` header value
3. Compute `HMAC-SHA256(webhook_secret, raw_body)`
4. Compare your computed signature with the received header using constant-time comparison

**Example webhook payload:**
```json
{
  "event_type": "attendee.registered",
  "event_id": "evt_abc123",
  "timestamp": "2026-03-10T14:30:00Z",
  "data": {
    "attendee_id": "att_xyz789",
    "event_id": "evt_abc123",
    "name": "Jane Developer",
    "email": "jane@example.com",
    "tier_name": "Early Bird",
    "ticket_number": "TKT-2026-00247"
  }
}
```

**Webhook payload `data` varies by event type:**
- `event.published`: `{event_id, name, starts_at, ticket_tiers_count}`
- `attendee.registered`: `{attendee_id, event_id, name, email, tier_name, ticket_number}`
- `attendee.checked_in`: `{attendee_id, event_id, checked_in_at}`
- `ticket.refunded`: `{attendee_id, event_id, refund_amount_cents, reason}`

**Verification example (Python):**
```python
import hmac
import hashlib

def verify_signature(secret, payload_bytes, received_signature):
    computed = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, received_signature)
```

---

### Get Event Analytics

Retrieve analytics data for an event.

**Endpoint:** `GET /events/{event_id}/analytics`

**Path Parameters:**
- `event_id` (string, required) - Event identifier

**Query Parameters:**
- `metric` (string, required) - One of: `registrations`, `revenue`, `check_ins`, `page_views`
- `period` (string, optional) - Aggregation: `hourly`, `daily`, or `weekly` (default: `daily`)
- `start_date` (string, optional) - Start of date range (YYYY-MM-DD)
- `end_date` (string, optional) - End of date range (YYYY-MM-DD)

**Responses:**

**200 OK**
```json
{
  "metric": "registrations",
  "period": "daily",
  "data_points": [
    {"timestamp": "2026-03-01T00:00:00Z", "value": 12},
    {"timestamp": "2026-03-02T00:00:00Z", "value": 28}
  ],
  "summary": {
    "total": 247,
    "average": 14.5,
    "peak": 45,
    "peak_timestamp": "2026-03-15T00:00:00Z"
  }
}
```

**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event not found
**422 Validation Failed** - Invalid metric or date range

**Example:**
```bash
curl "https://api.eventforge.example.com/v2/events/evt_abc123/analytics?metric=registrations&period=daily&start_date=2026-03-01&end_date=2026-03-31" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

---

### Update Event Status

Change an event's status. Valid transitions: `draft` → `published`, `draft` → `cancelled`, `published` → `cancelled`.

**Endpoint:** `PATCH /events/{event_id}/status`

**Path Parameters:**
- `event_id` (string, required) - Event identifier

**Request Body:**
```json
{"status": "published"}
```

Or for cancellation:
```json
{"status": "cancelled", "cancellation_reason": "Venue no longer available"}
```

**Required fields:** `status`
**Note:** `cancellation_reason` is required when status is `cancelled`. Publishing requires at least one ticket tier. Cancelling a published event triggers refunds for all attendees.

**Responses:**

**200 OK**
```json
{
  "event_id": "evt_abc123",
  "status": "published",
  "updated_at": "2026-02-15T12:00:00Z",
  "transition_details": {"from": "draft", "to": "published", "ticket_tiers_count": 2}
}
```

**400 Bad Request** - Invalid status transition (e.g., published → draft)
**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event not found
**422 Validation Failed** - Cancellation reason required, or no ticket tiers for publishing

---

### Transfer Ticket

Transfer a ticket from one attendee to another.

**Endpoint:** `POST /events/{event_id}/attendees/{attendee_id}/transfer`

**Path Parameters:**
- `event_id` (string, required) - Event identifier
- `attendee_id` (string, required) - Current ticket holder's attendee ID

**Request Body:**
```json
{
  "new_attendee": {
    "name": "Bob Builder",
    "email": "bob@example.com",
    "notification_preferences": {"email_updates": true, "sms_updates": false}
  },
  "notify_original": true
}
```

**Required fields:** `new_attendee` (with `name` and `email`)

**Responses:**

**200 OK**
```json
{
  "new_attendee_id": "att_new123",
  "new_ticket_number": "TKT-2026-00248",
  "original_attendee_notified": true
}
```

**400 Bad Request** - Event is cancelled or ticket already used (checked in)
**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event or attendee not found

---

### Refund Ticket

Process a refund for a registered attendee.

**Endpoint:** `POST /events/{event_id}/attendees/{attendee_id}/refund`

**Path Parameters:**
- `event_id` (string, required) - Event identifier
- `attendee_id` (string, required) - Attendee to refund

**Request Body (full refund):**
```json
{"type": "full", "reason": "customer_request", "notify_attendee": true}
```

**Request Body (partial refund):**
```json
{
  "type": "partial",
  "amount_cents": 5000,
  "reason": "event_change",
  "reason_details": "Keynote speaker cancelled",
  "notify_attendee": true
}
```

**Required fields:** `type` (full|partial), `reason` (duplicate|event_change|customer_request|other)
**Conditional:** `amount_cents` required when type is `partial`. `reason_details` required when reason is `other`.

**Responses:**

**200 OK**
```json
{
  "refund_id": "ref_abc123",
  "amount_refunded_cents": 9900,
  "attendee_status": "cancelled",
  "refund_processed_at": "2026-03-20T16:00:00Z"
}
```

**400 Bad Request** - Already refunded or event hasn't been published
**401 Unauthorized** - Invalid or missing API key
**404 Not Found** - Event or attendee not found
**422 Validation Failed** - Partial refund amount exceeds original charge, or `reason_details` missing when reason is "other"