"""
EventForge API Format Comparison Test - Multi-Model Support
=============================================================

Tests 4 documentation formats against cloud LLMs:
- OpenAPI JSON (machine-readable standard)
- YAML (compact structured)
- DON (error-optimized)
- Markdown (developer documentation)

This uses a NOVEL API (EventForge) that is NOT in LLM training data.

Usage:
    # Test with Claude (default)
    python test_eventforge_formats.py --anthropic

    # Test with Claude, specific model
    python test_eventforge_formats.py --anthropic --model claude-sonnet-4-20250514

    # Test with OpenAI
    python test_eventforge_formats.py --openai --model gpt-4o

    # Test specific format only
    python test_eventforge_formats.py --anthropic --format YAML

    # Quick test (1 run per format)
    python test_eventforge_formats.py --anthropic --runs 1
"""

import anthropic
from openai import OpenAI
import tiktoken
import json
import requests
import time
import os
import argparse
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import hashlib

load_dotenv()

# Constants
API_KEY = os.getenv('EVENTFORGE_API_KEY', 'ef_test_key_67890')
API_BASE_URL = os.getenv('EVENTFORGE_API_URL', 'http://localhost:3001/v2')

encoding = tiktoken.get_encoding("cl100k_base")


class EventForgeFormatTester:
    def __init__(self, use_openai=False, model_name=None, runs_per_format=10):
        self.use_openai = use_openai
        self.runs_per_format = runs_per_format

        if use_openai:
            self.model_name = model_name or "gpt-4o"
            self.provider = "openai"
            self.openai_client = OpenAI(
                api_key=os.getenv('OPENAI_API_KEY')
            )
            print(f"Using OPENAI model: {self.model_name}")
        else:
            self.model_name = model_name or "claude-sonnet-4-20250514"
            self.provider = "anthropic"
            self.anthropic_client = anthropic.Anthropic(
                api_key=os.getenv('ANTHROPIC_API_KEY')
            )
            print(f"Using ANTHROPIC model: {self.model_name}")

        # Get script directory and locate sibling directories
        self.script_dir = Path(__file__).parent
        self.repo_dir = self.script_dir.parent
        self.api_docs_dir = self.repo_dir / 'api_docs'
        self.test_tasks_dir = self.repo_dir / 'test_tasks'

        # Create output directories
        (self.repo_dir / 'results').mkdir(exist_ok=True)
        (self.repo_dir / 'logs').mkdir(exist_ok=True)

        # Load formats and tasks
        self.formats = self.load_all_formats()

        tasks_file = self.test_tasks_dir / 'eventforge_tasks.json'
        with open(tasks_file) as f:
            self.tasks = json.load(f)['tasks']

    def load_all_formats(self):
        """Load all documentation formats from api_docs/."""
        formats = {}

        format_files = {
            'OPENAPI': 'eventforge_openapi.json',
            'YAML': 'eventforge_yaml.yaml',
            'DON': 'eventforge_don.don',
            'MARKDOWN': 'eventforge_markdown.md',
        }

        for format_name, filename in format_files.items():
            filepath = self.api_docs_dir / filename

            if not filepath.exists():
                print(f"  Warning: missing {filepath}")
                continue

            with open(filepath) as f:
                content = f.read()
                formats[format_name] = {
                    'content': content,
                    'tokens': len(encoding.encode(content)),
                }

            print(f"  Loaded {format_name}: {formats[format_name]['tokens']} tokens")

        if not formats:
            raise FileNotFoundError(f"No API documentation files found in {self.api_docs_dir}")

        return formats

    def call_anthropic(self, prompt):
        """Call Anthropic Claude."""
        try:
            message = self.anthropic_client.messages.create(
                model=self.model_name,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )

            return {
                'success': True,
                'text': message.content[0].text,
                'input_tokens': message.usage.input_tokens,
                'output_tokens': message.usage.output_tokens,
                'total_tokens': message.usage.input_tokens + message.usage.output_tokens,
            }
        except Exception as e:
            return {
                'success': False,
                'text': None,
                'error': str(e),
                'input_tokens': 0,
                'output_tokens': 0,
                'total_tokens': 0,
            }

    def call_openai(self, prompt):
        """Call OpenAI GPT."""
        try:
            if 'gpt-5' in self.model_name.lower() or 'o1' in self.model_name.lower():
                response = self.openai_client.chat.completions.create(
                    model=self.model_name,
                    max_completion_tokens=2000,
                    messages=[{"role": "user", "content": prompt}],
                )
            else:
                response = self.openai_client.chat.completions.create(
                    model=self.model_name,
                    max_tokens=2000,
                    temperature=0,
                    messages=[{"role": "user", "content": prompt}],
                )

            return {
                'success': True,
                'text': response.choices[0].message.content,
                'input_tokens': response.usage.prompt_tokens,
                'output_tokens': response.usage.completion_tokens,
                'total_tokens': response.usage.total_tokens,
            }
        except Exception as e:
            return {
                'success': False,
                'text': None,
                'error': str(e),
                'input_tokens': 0,
                'output_tokens': 0,
                'total_tokens': 0,
            }

    def generate_code(self, task, docs_content, format_name):
        """Generate code using the configured model."""

        prompt = f"""You are helping test EventForge API integration.

API Configuration:
- Base URL: {API_BASE_URL}
- Your API Key: Available as API_KEY variable (value: {API_KEY})

API Documentation ({format_name} format):
{docs_content}

Task: {task['prompt']}

Generate Python code that uses the requests library to accomplish this task.
Your code should:
1. Use the EventForge API with proper authentication (Bearer token)
2. Store the final result in a variable called 'result'
3. Be executable as-is (no placeholders)
4. Include proper error handling with try/except

Respond with ONLY the Python code, nothing else."""

        if self.use_openai:
            gen_result = self.call_openai(prompt)
        else:
            gen_result = self.call_anthropic(prompt)

        if not gen_result['success']:
            return {
                'success': False,
                'code': None,
                'hash': None,
                'input_tokens': gen_result['input_tokens'],
                'output_tokens': gen_result['output_tokens'],
                'error': gen_result.get('error'),
            }

        # Extract code from markdown fences if present
        code = gen_result['text']
        if '```python' in code:
            code = code.split('```python')[1].split('```')[0].strip()
        elif '```' in code:
            code = code.split('```')[1].split('```')[0].strip()

        return {
            'success': True,
            'code': code,
            'hash': hashlib.md5(code.encode()).hexdigest(),
            'input_tokens': gen_result['input_tokens'],
            'output_tokens': gen_result['output_tokens'],
        }

    def analyze_code(self, code):
        """Analyze generated code for error handling patterns."""
        if not code:
            return {
                'has_try_except': False,
                'has_status_check': False,
                'has_auth_header': False,
                'lines_of_code': 0,
            }

        code_lower = code.lower()

        return {
            'has_try_except': 'try:' in code and 'except' in code,
            'has_status_check': 'status_code' in code_lower or 'response.ok' in code_lower,
            'has_auth_header': 'authorization' in code_lower and 'bearer' in code_lower,
            'lines_of_code': len([l for l in code.split('\n') if l.strip() and not l.strip().startswith('#')]),
        }

    def execute_code(self, code, task):
        """Execute generated code and verify the result."""
        try:
            exec_globals = {
                'requests': requests,
                'API_KEY': API_KEY,
                'API_BASE_URL': API_BASE_URL,
                'result': None,
                'json': json,
                'time': time,
            }

            exec(code, exec_globals)
            result = exec_globals.get('result')

            passed = self.verify_result(task['verification'], result)

            return {
                'success': True,
                'passed': passed,
                'result': result,
                'result_type': type(result).__name__ if result is not None else 'None',
            }
        except Exception as e:
            return {
                'success': False,
                'passed': False,
                'error': str(e),
                'error_type': type(e).__name__,
            }

    def verify_result(self, verification, result):
        """Verify the API call produced the expected outcome."""
        check_type = verification.get('check')
        headers = {'Authorization': f'Bearer {API_KEY}'}

        try:
            if check_type == 'event_exists':
                if not result or not isinstance(result, dict):
                    return False
                return 'event_id' in result or 'name' in result

            elif check_type == 'tier_exists':
                if not result:
                    return False
                # May be a list of tiers or a single tier object
                if isinstance(result, list):
                    return len(result) > 0 and ('tier_id' in result[0] or 'name' in result[0])
                if isinstance(result, dict):
                    return 'tier_id' in result or 'tiers' in result
                return False

            elif check_type == 'attendee_exists':
                if not result or not isinstance(result, dict):
                    return False
                return 'attendee_id' in result or 'ticket_number' in result

            elif check_type == 'webhook_exists':
                if not result or not isinstance(result, dict):
                    return False
                return 'webhook_id' in result

            elif check_type == 'analytics_returned':
                if not result or not isinstance(result, dict):
                    return False
                return 'data_points' in result or 'summary' in result or 'metric' in result

            elif check_type == 'status_updated':
                if not result or not isinstance(result, dict):
                    return False
                return 'status' in result or 'transition_details' in result

            elif check_type == 'transfer_completed':
                if not result or not isinstance(result, dict):
                    return False
                return 'new_attendee_id' in result or 'new_ticket_number' in result

            elif check_type == 'refund_processed':
                if not result or not isinstance(result, dict):
                    return False
                return 'refund_id' in result or 'amount_refunded_cents' in result

            elif check_type == 'returns_list':
                return isinstance(result, list) and len(result) >= verification.get('min_items', 0)

            return False
        except Exception as e:
            print(f"  Verification error ({check_type}): {str(e)}")
            return False

    def run_test(self, test_format=None):
        """Run the complete format comparison test."""

        print("\n" + "=" * 70)
        print("EVENTFORGE API FORMAT COMPARISON TEST")
        print("=" * 70)
        print(f"Started: {datetime.now().isoformat()}")
        print(f"Model: {self.model_name} ({self.provider})")
        print(f"API: {API_BASE_URL}")
        print(f"Runs per format: {self.runs_per_format}")
        print()

        # Health check
        print("Checking API availability...")
        try:
            response = requests.get(f"{API_BASE_URL}/health", timeout=2)
            if response.status_code == 200:
                print("  EventForge API is running\n")
            else:
                print(f"  API returned {response.status_code}\n")
        except Exception:
            print("  Cannot connect to EventForge API!")
            print(f"  Expected health endpoint at: {API_BASE_URL}/health")
            return

        # Step 1: Token counts
        print("=" * 70)
        print("STEP 1: DOCUMENTATION TOKEN COUNTS")
        print("=" * 70)
        print()

        for format_name, data in self.formats.items():
            print(f"  {format_name:10s}  {data['tokens']:5d} tokens")

        # Filter formats if requested
        formats_to_test = self.formats
        if test_format:
            if test_format in self.formats:
                formats_to_test = {test_format: self.formats[test_format]}
                print(f"\nTesting ONLY: {test_format}")
            else:
                print(f"\nFormat '{test_format}' not found!")
                print(f"Available: {', '.join(self.formats.keys())}")
                return

        # Step 2: Code generation and execution
        print(f"\n{'=' * 70}")
        print("STEP 2: CODE GENERATION & EXECUTION")
        print("=" * 70)
        print()

        all_results = []

        for format_name, format_data in formats_to_test.items():
            print(f"\nTesting {format_name}:")
            print("-" * 70)

            for task in self.tasks:
                print(f"  Task: {task['task_id']}")

                for run in range(self.runs_per_format):
                    print(f"    Run {run + 1}/{self.runs_per_format}...", end=' ', flush=True)

                    # Generate code
                    gen_result = self.generate_code(task, format_data['content'], format_name)

                    if not gen_result['success']:
                        print(f"Generation failed: {gen_result.get('error', 'unknown')}")
                        all_results.append({
                            'timestamp': datetime.now().isoformat(),
                            'format': format_name,
                            'model': self.model_name,
                            'provider': self.provider,
                            'task_id': task['task_id'],
                            'complexity': task.get('complexity', 'unknown'),
                            'run': run,
                            'has_error_handling': False,
                            'execution_success': False,
                            'verification_passed': False,
                            'input_tokens': gen_result['input_tokens'],
                            'output_tokens': gen_result['output_tokens'],
                            'code_hash': None,
                            'generated_code': None,
                            'execution_error': gen_result.get('error'),
                        })
                        continue

                    # Analyze code
                    analysis = self.analyze_code(gen_result['code'])

                    # Execute code
                    exec_result = self.execute_code(gen_result['code'], task)

                    # Record result
                    all_results.append({
                        'timestamp': datetime.now().isoformat(),
                        'format': format_name,
                        'model': self.model_name,
                        'provider': self.provider,
                        'task_id': task['task_id'],
                        'complexity': task.get('complexity', 'unknown'),
                        'run': run,
                        'has_error_handling': analysis['has_try_except'],
                        'execution_success': exec_result['success'],
                        'verification_passed': exec_result['passed'],
                        'input_tokens': gen_result['input_tokens'],
                        'output_tokens': gen_result['output_tokens'],
                        'code_hash': gen_result['hash'],
                        'generated_code': gen_result['code'],
                        'execution_error': exec_result.get('error'),
                    })

                    # Print status
                    if exec_result['passed']:
                        print("PASS")
                    elif exec_result['success']:
                        print("FAIL (executed but verification failed)")
                    else:
                        error_msg = exec_result.get('error', 'unknown')[:50]
                        print(f"FAIL ({error_msg}...)")

                    # Rate limiting
                    time.sleep(0.5)

        # Final results
        print(f"\n{'=' * 70}")
        print("FINAL RESULTS")
        print("=" * 70)
        print()

        format_stats = {}
        for format_name in formats_to_test.keys():
            format_data = [r for r in all_results if r['format'] == format_name]

            if format_data:
                format_stats[format_name] = {
                    'error_handling_rate': sum(r['has_error_handling'] for r in format_data) / len(format_data),
                    'execution_rate': sum(r['execution_success'] for r in format_data) / len(format_data),
                    'pass_rate': sum(r['verification_passed'] for r in format_data) / len(format_data),
                    'tokens': self.formats[format_name]['tokens'],
                }

        print(f"{'Format':<12s} {'Tokens':<10s} {'Error Handling':<15s} {'Pass Rate':<15s}")
        print("-" * 70)

        for name in formats_to_test.keys():
            if name in format_stats:
                stats = format_stats[name]
                print(
                    f"{name:<12s} {stats['tokens']:<10d} "
                    f"{stats['error_handling_rate']*100:>6.0f}%        "
                    f"{stats['pass_rate']*100:>6.0f}%"
                )

        # Winner analysis
        best_format = None
        best_score = 0

        if len(format_stats) > 1:
            print(f"\n{'=' * 70}")
            print("WINNER ANALYSIS")
            print("=" * 70)

            baseline_tokens = max(s['tokens'] for s in format_stats.values())

            print(f"\nToken Efficiency (vs baseline of {baseline_tokens} tokens):")
            for name in sorted(format_stats.keys(), key=lambda x: format_stats[x]['tokens']):
                stats = format_stats[name]
                reduction = (baseline_tokens - stats['tokens']) / baseline_tokens * 100
                print(f"  {name:<12s} {stats['tokens']:>5d} tokens ({reduction:>5.1f}% reduction)")

            print(f"\nCode Quality (error handling x pass rate):")
            for name in sorted(
                format_stats.keys(),
                key=lambda x: format_stats[x]['error_handling_rate'] * format_stats[x]['pass_rate'],
                reverse=True,
            ):
                stats = format_stats[name]
                quality = stats['error_handling_rate'] * stats['pass_rate']
                print(f"  {name:<12s} {quality*100:>5.1f}%")

            print(f"\nBalanced Score (token efficiency x code quality):")
            for name, stats in format_stats.items():
                token_efficiency = 1 - (stats['tokens'] - baseline_tokens) / baseline_tokens
                code_quality = stats['error_handling_rate'] * stats['pass_rate']
                score = token_efficiency * code_quality

                print(f"  {name:<12s} {score:.3f}")

                if score > best_score:
                    best_score = score
                    best_format = name

            print(f"\n  Overall Winner: {best_format} (score: {best_score:.3f})")
        else:
            best_format = list(format_stats.keys())[0] if format_stats else None

        # Save results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        results_file = self.repo_dir / 'results' / f'eventforge_format_test_{self.provider}_{timestamp}.json'

        with open(results_file, 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'model': self.model_name,
                'provider': self.provider,
                'api': 'EventForge',
                'format_stats': format_stats,
                'all_results': all_results,
                'winner': best_format,
                'best_score': best_score if len(format_stats) > 1 else 0,
            }, f, indent=2)

        print(f"\nResults saved to: {results_file}")
        print(f"\n{'=' * 70}")
        print("TEST COMPLETE")
        print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description='Test API documentation formats with EventForge API'
    )
    parser.add_argument(
        '--anthropic', action='store_true',
        help='Use Anthropic Claude model (default)',
    )
    parser.add_argument(
        '--openai', action='store_true',
        help='Use OpenAI GPT model',
    )
    parser.add_argument(
        '--model',
        help='Model name (default: claude-sonnet-4 for anthropic, gpt-4o for openai)',
    )
    parser.add_argument(
        '--format',
        help='Test only specific format (OPENAPI, YAML, DON, MARKDOWN)',
    )
    parser.add_argument(
        '--runs', type=int, default=10,
        help='Runs per format per task (default: 10)',
    )

    args = parser.parse_args()

    # Determine provider
    if args.openai:
        use_openai = True
        if not os.getenv('OPENAI_API_KEY'):
            print("OPENAI_API_KEY not found in environment.")
            print("Set it in .env file or export OPENAI_API_KEY=your_key")
            return
    else:
        use_openai = False
        if not os.getenv('ANTHROPIC_API_KEY'):
            print("ANTHROPIC_API_KEY not found in environment.")
            print("Set it in .env file or export ANTHROPIC_API_KEY=your_key")
            return

    tester = EventForgeFormatTester(
        use_openai=use_openai,
        model_name=args.model,
        runs_per_format=args.runs,
    )
    tester.run_test(test_format=args.format)


if __name__ == '__main__':
    main()
