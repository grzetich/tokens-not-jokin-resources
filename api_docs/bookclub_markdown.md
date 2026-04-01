# BookClub API Documentation

Version 1.0 | Base URL: `https://api.bookclub.example.com/v1`

## Authentication

All endpoints require a Bearer token in the Authorization header:

```
Authorization: Bearer YOUR_API_KEY
```

## Endpoints

### Add Book to Club

Add a book to your club's reading list.

**Endpoint:** `POST /clubs/{club_id}/books`

**Path Parameters:**
- `club_id` (string, required) - Club identifier

**Request Body:**
```json
{
  "title": "string (required)",
  "author": "string (required)",
  "isbn": "string (optional, 13 digits)",
  "start_date": "string (optional, YYYY-MM-DD)",
  "chapters_per_week": "integer (optional)"
}
```

**Responses:**

**201 Created**
```json
{
  "book_id": "abc123",
  "title": "The Great Gatsby",
  "status": "upcoming"
}
```

**401 Unauthorized** - Invalid or missing API key

**404 Not Found** - Club not found

**422 Validation Failed** - Invalid ISBN format (must be 13 digits) or invalid date format (must be YYYY-MM-DD)

**Example:**
```bash
curl -X POST https://api.bookclub.example.com/v1/clubs/literary-classics/books \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "The Great Gatsby",
    "author": "F. Scott Fitzgerald",
    "isbn": "9780743273565",
    "start_date": "2024-04-01",
    "chapters_per_week": 3
  }'
```

---

### Get Reading Schedule

Retrieve your club's reading schedule with optional filtering.

**Endpoint:** `GET /clubs/{club_id}/reading-schedule`

**Path Parameters:**
- `club_id` (string, required) - Club identifier

**Query Parameters:**
- `status` (string, optional) - Filter by book status
  - Values: `upcoming`, `current`, `completed`, `all`
  - Default: `current`
- `start_date` (string, optional) - Filter books starting on or after this date (YYYY-MM-DD)

**Responses:**

**200 OK**
```json
[
  {
    "book_id": "abc123",
    "title": "The Great Gatsby",
    "current_chapter": 5,
    "next_discussion": "2024-04-15T19:00:00Z"
  }
]
```

**401 Unauthorized** - Invalid or missing API key

**404 Not Found** - Club not found

**Example:**
```bash
curl https://api.bookclub.example.com/v1/clubs/literary-classics/reading-schedule?status=current \
  -H "Authorization: Bearer YOUR_API_KEY"
```

---

### Create Discussion

Create a discussion thread for a book.

**Endpoint:** `POST /clubs/{club_id}/discussions`

**Path Parameters:**
- `club_id` (string, required) - Club identifier

**Request Body:**
```json
{
  "book_id": "string (required)",
  "title": "string (required)",
  "chapter_range": "string (optional, e.g., '1-5' or 'all')",
  "scheduled_for": "string (optional, ISO 8601 datetime)"
}
```

**Responses:**

**201 Created**
```json
{
  "discussion_id": "disc456",
  "scheduled_for": "2024-04-15T19:00:00Z",
  "book_title": "The Great Gatsby"
}
```

**401 Unauthorized** - Invalid or missing API key

**404 Not Found** - Club or book not found

**422 Validation Failed** - Invalid chapter range or datetime format

**Example:**
```bash
curl -X POST https://api.bookclub.example.com/v1/clubs/literary-classics/discussions \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "book_id": "abc123",
    "title": "Chapters 1-3: First impressions",
    "chapter_range": "1-3",
    "scheduled_for": "2024-04-15T19:00:00Z"
  }'
```

---

### Update Reading Notes

Add or update your reading notes for a book.

**Endpoint:** `PUT /books/{book_id}/notes`

**Path Parameters:**
- `book_id` (string, required) - Book identifier

**Request Body:**
```json
{
  "content": "string (required, Markdown format)",
  "chapter": "integer (optional)",
  "page": "integer (optional)",
  "is_spoiler": "boolean (optional, default: false)"
}
```

**Responses:**

**200 OK** - Note updated
```json
{
  "note_id": "note789",
  "created_at": "2024-03-01T10:00:00Z",
  "updated_at": "2024-04-01T15:30:00Z"
}
```

**201 Created** - Note created (first time)

**401 Unauthorized** - Invalid or missing API key

**404 Not Found** - Book not found

**422 Validation Failed** - Invalid chapter or page number (must be positive integers)

**Example:**
```bash
curl -X PUT https://api.bookclub.example.com/v1/books/abc123/notes \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "The green light symbolizes Gatsby'\''s hopes and dreams",
    "chapter": 1,
    "page": 21,
    "is_spoiler": false
  }'
```

---

### Get Reading History

Retrieve a member's reading history with pagination.

**Endpoint:** `GET /members/{member_id}/reading-history`

**Path Parameters:**
- `member_id` (string, required) - Member identifier

**Query Parameters:**
- `year` (integer, optional) - Filter by year (e.g., 2024)
- `club_id` (string, optional) - Filter by specific club
- `page` (integer, optional) - Page number (default: 1, min: 1)
- `per_page` (integer, optional) - Results per page (default: 25, min: 1, max: 100)

**Responses:**

**200 OK**
```json
{
  "books": [
    {
      "book_id": "abc123",
      "title": "The Great Gatsby",
      "completed_date": "2024-03-15",
      "club_name": "Literary Classics"
    }
  ],
  "total_count": 42,
  "page": 1
}
```

**401 Unauthorized** - Invalid or missing API key

**404 Not Found** - Member not found

**Example:**
```bash
curl https://api.bookclub.example.com/v1/members/user123/reading-history?year=2024&per_page=10 \
  -H "Authorization: Bearer YOUR_API_KEY"
```

---

### Create Poll

Create a poll for selecting the next book to read.

**Endpoint:** `POST /clubs/{club_id}/polls`

**Path Parameters:**
- `club_id` (string, required) - Club identifier

**Request Body:**
```json
{
  "question": "string (required)",
  "options": [
    {
      "book_title": "string (required)",
      "author": "string (required)"
    }
  ],
  "closes_at": "string (optional, ISO 8601 datetime)"
}
```

**Requirements:**
- `options` array must contain 2-10 items
- Each option must have `book_title` and `author`
- `closes_at` must be a future datetime if provided

**Responses:**

**201 Created**
```json
{
  "poll_id": "poll123",
  "question": "What should we read next?",
  "options": [
    {
      "book_title": "1984",
      "author": "George Orwell"
    },
    {
      "book_title": "Pride and Prejudice",
      "author": "Jane Austen"
    }
  ],
  "closes_at": "2024-04-22T23:59:59Z",
  "vote_count": 0
}
```

**401 Unauthorized** - Not authorized (must be club admin)

**422 Validation Failed** - Invalid poll data (must have 2-10 options, or invalid datetime format)

**Example:**
```bash
curl -X POST https://api.bookclub.example.com/v1/clubs/literary-classics/polls \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What should we read next?",
    "options": [
      {"book_title": "1984", "author": "George Orwell"},
      {"book_title": "Pride and Prejudice", "author": "Jane Austen"},
      {"book_title": "To Kill a Mockingbird", "author": "Harper Lee"}
    ],
    "closes_at": "2024-04-22T23:59:59Z"
  }'
```

---

## Error Handling

All endpoints follow a consistent error response format:

```json
{
  "error": "Description of what went wrong"
}
```

### Common Status Codes

- `200 OK` - Request succeeded
- `201 Created` - Resource created successfully
- `401 Unauthorized` - Missing or invalid API key
- `404 Not Found` - Resource not found
- `422 Validation Failed` - Request validation failed

### Error Handling Best Practices

Always check the response status code and handle errors appropriately:

```python
import requests

headers = {'Authorization': f'Bearer {API_KEY}'}

try:
    response = requests.post(url, headers=headers, json=data)
    
    if response.status_code == 201:
        result = response.json()
        # Handle success
    elif response.status_code == 401:
        print("Authentication failed - check your API key")
    elif response.status_code == 404:
        print("Resource not found")
    elif response.status_code == 422:
        error = response.json()
        print(f"Validation failed: {error['error']}")
    else:
        print(f"Unexpected error: {response.status_code}")
        
except requests.exceptions.RequestException as e:
    print(f"Network error: {e}")
```

---

## Rate Limiting

All API endpoints are rate limited:
- **1,000 requests per hour** for authenticated requests
- Check response headers for rate limit status:
  - `X-RateLimit-Remaining` - Requests remaining in current window
  - `X-RateLimit-Reset` - Unix timestamp when the limit resets

When you exceed the rate limit, you'll receive a `429 Too Many Requests` response.

---

## Date and Time Formats

The API uses standardized date and time formats:

**Dates:** ISO 8601 date format
- Format: `YYYY-MM-DD`
- Example: `2024-04-15`

**Datetimes:** ISO 8601 datetime format with timezone
- Format: `YYYY-MM-DDTHH:MM:SSZ`
- Example: `2024-04-15T19:30:00Z`
- Always in UTC (Z suffix)

---

## SDK and Libraries

### Python Example

```python
import requests
from datetime import datetime, timedelta

class BookClubAPI:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.bookclub.example.com/v1"
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    def add_book(self, club_id, title, author, **kwargs):
        """Add a book to the club's reading list"""
        data = {
            "title": title,
            "author": author,
            **kwargs
        }
        response = requests.post(
            f"{self.base_url}/clubs/{club_id}/books",
            headers=self.headers,
            json=data
        )
        response.raise_for_status()
        return response.json()
    
    def get_schedule(self, club_id, status="current"):
        """Get the club's reading schedule"""
        response = requests.get(
            f"{self.base_url}/clubs/{club_id}/reading-schedule",
            headers=self.headers,
            params={"status": status}
        )
        response.raise_for_status()
        return response.json()

# Usage
api = BookClubAPI("your_api_key_here")

# Add a book
book = api.add_book(
    club_id="literary-classics",
    title="The Great Gatsby",
    author="F. Scott Fitzgerald",
    start_date="2024-04-01",
    chapters_per_week=3
)
print(f"Added book: {book['book_id']}")

# Get current schedule
schedule = api.get_schedule("literary-classics")
for book in schedule:
    print(f"Reading: {book['title']} - Chapter {book['current_chapter']}")
```

---

## Support

For questions or issues:
- Email: support@bookclub.example.com
- Documentation: https://docs.bookclub.example.com
- API Status: https://status.bookclub.example.com