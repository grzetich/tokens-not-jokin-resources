"""
Mock BookClub API Server
=========================

A working API server for testing documentation formats.
This API is NOT in any LLM training data (it's brand new).

Run: python bookclub_api_server.py
Test: curl http://localhost:3000/v1/clubs/test/books
"""

from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import json
import uuid

app = Flask(__name__)

# In-memory storage
books = {}
discussions = {}
notes = {}
polls = {}
reading_history = {}

# Valid API key for testing
VALID_API_KEY = "bc_test_key_12345"

def require_auth():
    """Check Authorization header"""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return jsonify({'error': 'Missing Authorization header'}), 401
    
    token = auth_header.replace('Bearer ', '')
    if token != VALID_API_KEY:
        return jsonify({'error': 'Invalid API key'}), 401
    
    return None

@app.route('/v1/clubs/<club_id>/books', methods=['POST'])
def add_book(club_id):
    """Add book to club's reading list"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    data = request.json
    
    # Validation
    if not data.get('title'):
        return jsonify({'error': 'title is required'}), 422
    if not data.get('author'):
        return jsonify({'error': 'author is required'}), 422
    
    # Validate ISBN if provided
    isbn = data.get('isbn', '')
    if isbn and (len(isbn) != 13 or not isbn.isdigit()):
        return jsonify({'error': 'ISBN must be 13 digits'}), 422
    
    # Validate date format if provided
    start_date = data.get('start_date')
    if start_date:
        try:
            datetime.strptime(start_date, '%Y-%m-%d')
        except ValueError:
            return jsonify({'error': 'start_date must be YYYY-MM-DD format'}), 422
    
    # Create book
    book_id = str(uuid.uuid4())[:8]
    book = {
        'book_id': book_id,
        'club_id': club_id,
        'title': data['title'],
        'author': data['author'],
        'isbn': isbn,
        'start_date': start_date,
        'chapters_per_week': data.get('chapters_per_week'),
        'status': 'upcoming',
        'created_at': datetime.now().isoformat()
    }
    
    books[book_id] = book
    
    return jsonify({
        'book_id': book_id,
        'title': book['title'],
        'status': book['status']
    }), 201

@app.route('/v1/clubs/<club_id>/reading-schedule', methods=['GET'])
def get_reading_schedule(club_id):
    """Get club's reading schedule"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    # Filter parameters
    status_filter = request.args.get('status', 'current')
    start_date_filter = request.args.get('start_date')
    
    # Filter books
    filtered_books = []
    for book in books.values():
        if book['club_id'] != club_id:
            continue
        
        if status_filter != 'all' and book['status'] != status_filter:
            continue
        
        if start_date_filter and book.get('start_date'):
            if book['start_date'] < start_date_filter:
                continue
        
        filtered_books.append({
            'book_id': book['book_id'],
            'title': book['title'],
            'current_chapter': book.get('current_chapter', 1),
            'next_discussion': book.get('next_discussion')
        })
    
    return jsonify(filtered_books), 200

@app.route('/v1/clubs/<club_id>/discussions', methods=['POST'])
def create_discussion(club_id):
    """Create discussion thread"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    data = request.json
    
    # Validation
    if not data.get('book_id'):
        return jsonify({'error': 'book_id is required'}), 422
    if not data.get('title'):
        return jsonify({'error': 'title is required'}), 422
    
    book_id = data['book_id']
    
    # Check if book exists
    if book_id not in books:
        return jsonify({'error': 'Book not found'}), 404
    
    # Validate datetime format if provided
    scheduled_for = data.get('scheduled_for')
    if scheduled_for:
        try:
            datetime.fromisoformat(scheduled_for.replace('Z', '+00:00'))
        except ValueError:
            return jsonify({'error': 'scheduled_for must be ISO 8601 format'}), 422
    
    # Create discussion
    discussion_id = str(uuid.uuid4())[:8]
    discussion = {
        'discussion_id': discussion_id,
        'club_id': club_id,
        'book_id': book_id,
        'title': data['title'],
        'chapter_range': data.get('chapter_range'),
        'scheduled_for': scheduled_for,
        'created_at': datetime.now().isoformat()
    }
    
    discussions[discussion_id] = discussion
    
    return jsonify({
        'discussion_id': discussion_id,
        'scheduled_for': scheduled_for,
        'book_title': books[book_id]['title']
    }), 201

@app.route('/v1/books/<book_id>/notes', methods=['PUT'])
def update_notes(book_id):
    """Add or update reading notes"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    # Check if book exists
    if book_id not in books:
        return jsonify({'error': 'Book not found'}), 404
    
    data = request.json
    
    # Validation
    if not data.get('content'):
        return jsonify({'error': 'content is required'}), 422
    
    chapter = data.get('chapter')
    page = data.get('page')
    
    if chapter is not None and chapter < 1:
        return jsonify({'error': 'chapter must be positive'}), 422
    if page is not None and page < 1:
        return jsonify({'error': 'page must be positive'}), 422
    
    # Create or update note
    note_key = f"{book_id}_{chapter or 0}_{page or 0}"
    is_new = note_key not in notes
    
    note = {
        'note_id': note_key,
        'book_id': book_id,
        'content': data['content'],
        'chapter': chapter,
        'page': page,
        'is_spoiler': data.get('is_spoiler', False),
        'created_at': notes.get(note_key, {}).get('created_at', datetime.now().isoformat()),
        'updated_at': datetime.now().isoformat()
    }
    
    notes[note_key] = note
    
    status_code = 201 if is_new else 200
    return jsonify({
        'note_id': note_key,
        'created_at': note['created_at'],
        'updated_at': note['updated_at']
    }), status_code

@app.route('/v1/members/<member_id>/reading-history', methods=['GET'])
def get_reading_history(member_id):
    """Get member's reading history"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    # Filter parameters
    year_filter = request.args.get('year', type=int)
    club_filter = request.args.get('club_id')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 25, type=int)
    
    if page < 1:
        page = 1
    if per_page < 1 or per_page > 100:
        per_page = 25
    
    # Mock reading history (would come from database)
    history = reading_history.get(member_id, [])
    
    # Filter by year and club
    filtered = []
    for item in history:
        if year_filter and item.get('completed_year') != year_filter:
            continue
        if club_filter and item.get('club_id') != club_filter:
            continue
        filtered.append(item)
    
    # Pagination
    total = len(filtered)
    start = (page - 1) * per_page
    end = start + per_page
    paginated = filtered[start:end]
    
    return jsonify({
        'books': paginated,
        'total_count': total,
        'page': page
    }), 200

@app.route('/v1/clubs/<club_id>/polls', methods=['POST'])
def create_poll(club_id):
    """Create poll for next book selection"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    data = request.json
    
    # Validation
    if not data.get('question'):
        return jsonify({'error': 'question is required'}), 422
    if not data.get('options'):
        return jsonify({'error': 'options is required'}), 422
    
    options = data['options']
    if not isinstance(options, list) or len(options) < 2 or len(options) > 10:
        return jsonify({'error': 'options must be array of 2-10 items'}), 422
    
    # Validate datetime if provided
    closes_at = data.get('closes_at')
    if closes_at:
        try:
            close_time = datetime.fromisoformat(closes_at.replace('Z', '+00:00'))
            if close_time < datetime.now():
                return jsonify({'error': 'closes_at must be in the future'}), 422
        except ValueError:
            return jsonify({'error': 'closes_at must be ISO 8601 format'}), 422
    
    # Create poll
    poll_id = str(uuid.uuid4())[:8]
    poll = {
        'poll_id': poll_id,
        'club_id': club_id,
        'question': data['question'],
        'options': options,
        'closes_at': closes_at,
        'vote_count': 0,
        'created_at': datetime.now().isoformat()
    }
    
    polls[poll_id] = poll
    
    return jsonify(poll), 201

@app.route('/v1/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'api': 'BookClub',
        'version': '1.0',
        'timestamp': datetime.now().isoformat()
    }), 200

@app.route('/')
def index():
    """API info page"""
    return jsonify({
        'api': 'BookClub API',
        'version': '1.0',
        'documentation': '/docs',
        'health': '/v1/health',
        'base_url': 'http://localhost:3000/v1',
        'authentication': {
            'type': 'Bearer token',
            'test_key': VALID_API_KEY
        },
        'endpoints': [
            'POST /v1/clubs/{club_id}/books',
            'GET /v1/clubs/{club_id}/reading-schedule',
            'POST /v1/clubs/{club_id}/discussions',
            'PUT /v1/books/{book_id}/notes',
            'GET /v1/members/{member_id}/reading-history',
            'POST /v1/clubs/{club_id}/polls'
        ]
    })

if __name__ == '__main__':
    print("="*70)
    print("BOOKCLUB API SERVER")
    print("="*70)
    print("\nMock API for testing documentation formats")
    print("This API is NOT in any LLM training data\n")
    print("Base URL: http://localhost:3000/v1")
    print(f"Test API Key: {VALID_API_KEY}\n")
    print("Example request:")
    print(f'  curl -H "Authorization: Bearer {VALID_API_KEY}" \\')
    print('       http://localhost:3000/v1/health')
    print("\n" + "="*70)
    
    app.run(debug=True, host='0.0.0.0', port=3000)