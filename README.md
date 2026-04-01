# Tokens Not Jokin' — Companion Repository

Research data, test harnesses, and API servers from *Tokens Not Jokin': How API Documentation Format Affects AI Code Generation* by Ed Grzetich.

## What's Here

```
api_docs/                          # API documentation in 4 formats x 2 APIs
  bookclub_yaml.yaml               # BookClub YAML (2,725 chars, 704 tokens)
  bookclub_openapi.json            # BookClub OpenAPI (13,495 chars, 2,588 tokens)
  bookclub_don.don                 # BookClub DON
  bookclub_markdown.md             # BookClub Markdown (10,977 chars, 2,926 tokens)
  eventforge_yaml.yaml             # EventForge YAML (8,475 chars, 2,007 tokens)
  eventforge_openapi.json          # EventForge OpenAPI (43,996 chars, 7,534 tokens)
  eventforge_don.don               # EventForge DON
  eventforge_markdown.md           # EventForge Markdown (14,540 chars, 4,091 tokens)

test_tasks/                        # Task definitions
  bookclub_tasks.json              # 6 BookClub tasks
  eventforge_tasks.json            # 10 EventForge tasks

servers/                           # Mock API servers (Flask)
  bookclub_api_server.py           # BookClub API — port 3000
  eventforge_api_server.py         # EventForge API — port 3001

test_harnesses/                    # Format comparison test runners
  test_bookclub_formats.py         # BookClub test runner
  test_eventforge_formats.py       # EventForge test runner

tools/                             # Utilities
  token_check.py                   # CI token budget checker
  openapi_to_yaml.py               # OpenAPI JSON → compact YAML converter
  report_results.py                # Test results summary generator

research/                          # All 21,462 test results as JSON
  cloud_results.json               # Claude Sonnet 4 + GPT-4o results
  eventforge_cloud_results.json    # EventForge cloud model results
  bookclub_phi4-mini_results.json  # Phi-4-mini on BookClub
  eventforge_phi4-mini_results.json # Phi-4-mini on EventForge
  qwen_results.json                # Qwen 2.5 Coder 7B results
  token_counts.json                # Token counts for all doc formats
```

## Quick Start

### 1. Install dependencies

```bash
pip install flask anthropic openai tiktoken python-dotenv
```

### 2. Start an API server

```bash
python servers/bookclub_api_server.py    # http://localhost:3000
python servers/eventforge_api_server.py  # http://localhost:3001
```

### 3. Run tests

```bash
# Set API keys in .env
echo "ANTHROPIC_API_KEY=your_key" > .env

# Run BookClub format comparison
python test_harnesses/test_bookclub_formats.py --anthropic --runs 1

# Run EventForge format comparison
python test_harnesses/test_eventforge_formats.py --anthropic --runs 1
```

### 4. Check token budgets

```bash
python tools/token_check.py api_docs/ --budget 10000
```

### 5. Convert OpenAPI to YAML

```bash
python tools/openapi_to_yaml.py api_docs/bookclub_openapi.json output.yaml
```

## Key Findings

- **YAML achieves 100% pass rates** across all models and APIs
- **OpenAPI causes 0% pass rates** on small models with complex APIs
- **Documentation format explains 10-127x more variance** in generated code than model choice
- **DON behavioral annotations produce 100% compliance** on cloud models

## License

Research data and test infrastructure for the book *Tokens Not Jokin'*.
