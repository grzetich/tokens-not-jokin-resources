"""
BookClub API Format Comparison Test - Multi-Model Support
==========================================================

Tests 4 documentation formats with local and cloud models:
- OpenAPI JSON (machine-readable standard)
- YAML (compact structured)
- TOON (tabular notation) (removed 01 February 2026; nonstandard not worth comparison)
- DON (error-optimized)
- Markdown (developer documentation)

This uses a NOVEL API (BookClub) that's NOT in LLM training data.

Start local model server before running:
# Download OVMS for Windows
curl -L https://github.com/openvinotoolkit/model_server/releases/download/v2025.3/ovms_windows_python_on.zip -o ovms.zip

# Extract it
tar -xf ovms.zip
ovms --rest_port 8000 --model_path C:\Users\edgrz\openvino-qwen\qwen25-coder-7b-npu --model_name qwen-coder --target_device NPU

Usage:
    # Test with local model (FREE!)
    python test_bookclub_formats.py --local
    
    # Test with Claude (costs ~$2)
    python test_bookclub_formats.py --anthropic --model claude-sonnet-4-20250514
    
    # Test with OpenAI (costs ~$1)
    python test_bookclub_formats.py --openai --model gpt-4o
    
    # Test specific format only
    python test_bookclub_formats.py --openai --format MARKDOWN
    
    # Quick test (1 run per format)
    python test_bookclub_formats.py --openai --runs 1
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
API_KEY = os.getenv('BOOKCLUB_API_KEY', 'bc_test_key_12345')
API_BASE_URL = os.getenv('BOOKCLUB_API_URL', 'http://localhost:3000/v1')
LOCAL_MODEL_URL = "http://localhost:8000"

encoding = tiktoken.get_encoding("cl100k_base")

class BookClubFormatTester:
    def __init__(self, use_local=False, use_openai=False, model_name=None, runs_per_format=10):
        self.use_local = use_local
        self.use_openai = use_openai
        self.runs_per_format = runs_per_format
        
       if use_local:
    import openvino_genai as ov_genai
    self.model_name = model_name or "qwen2.5-coder-7b"
    self.provider = "openvino"
    model_path = r"C:\Users\edgrz\openvino-qwen\qwen25-coder-7b-npu"
    pipeline_config = {
        "MAX_PROMPT_LEN": 2048,
        "MIN_RESPONSE_LEN": 512
    }
    print(f"Loading local model from {model_path}...")
    self.local_pipe = ov_genai.LLMPipeline(model_path, "NPU", pipeline_config)
    print(f"Using LOCAL model: {self.model_name}")
        elif use_openai:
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
        
        # Get script directory
        self.script_dir = Path(__file__).parent
        self.api_docs_dir = self.script_dir / 'api_docs'
        self.test_tasks_dir = self.script_dir / 'test_tasks'
        
        # Create directories
        (self.script_dir / 'results').mkdir(exist_ok=True)
        (self.script_dir / 'logs').mkdir(exist_ok=True)
        
        # Load formats and tasks
        self.formats = self.load_all_formats()
        
        tasks_file = self.test_tasks_dir / 'bookclub_tasks.json'
        with open(tasks_file) as f:
            self.tasks = json.load(f)['tasks']
    
    def load_all_formats(self):
        """Load all documentation formats"""
        formats = {}
        
        format_files = {
            'OPENAPI': 'bookclub_openapi.json',
            'YAML': 'bookclub_yaml.yaml',
            # 'TOON': 'bookclub_toon.toon',
            'DON': 'bookclub_don.don',
            'MARKDOWN': 'bookclub_markdown.md'  # NEW!
        }
        
        for format_name, filename in format_files.items():
            filepath = self.api_docs_dir / filename
            
            if not filepath.exists():
                print(f"⚠️  Missing: {filepath}")
                continue
            
            with open(filepath) as f:
                content = f.read()
                formats[format_name] = {
                    'content': content,
                    'tokens': len(encoding.encode(content))
                }
            
            print(f"✓ Loaded {format_name}: {formats[format_name]['tokens']} tokens")
        
        if not formats:
            raise FileNotFoundError(f"No API documentation files found in {self.api_docs_dir}")
        
        return formats
    
    def call_local(self, prompt):
    """Call local OpenVINO model directly"""
    try:
        result = self.local_pipe.generate(prompt, max_new_tokens=2000)
        return {
            'success': True,
            'text': result,
            'input_tokens': 0,
            'output_tokens': 0,
            'total_tokens': 0
        }
    except Exception as e:
        return {
            'success': False,
            'text': None,
            'error': str(e),
            'input_tokens': 0,
            'output_tokens': 0,
            'total_tokens': 0
        }
    
    def call_anthropic(self, prompt):
        """Call Anthropic Claude"""
        try:
            message = self.anthropic_client.messages.create(
                model=self.model_name,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )
            
            return {
                'success': True,
                'text': message.content[0].text,
                'input_tokens': message.usage.input_tokens,
                'output_tokens': message.usage.output_tokens,
                'total_tokens': message.usage.input_tokens + message.usage.output_tokens
            }
        except Exception as e:
            return {
                'success': False,
                'text': None,
                'error': str(e),
                'input_tokens': 0,
                'output_tokens': 0,
                'total_tokens': 0
            }
    
    def call_openai(self, prompt):
        """Call OpenAI GPT"""
        try:
            # GPT-5+ models use max_completion_tokens instead of max_tokens
            if 'gpt-5' in self.model_name.lower() or 'o1' in self.model_name.lower():
                response = self.openai_client.chat.completions.create(
                    model=self.model_name,
                    max_completion_tokens=2000,
                    messages=[{"role": "user", "content": prompt}]
                )
            else:
                response = self.openai_client.chat.completions.create(
                    model=self.model_name,
                    max_tokens=2000,
                    temperature=0,
                    messages=[{"role": "user", "content": prompt}]
                )
            
            return {
                'success': True,
                'text': response.choices[0].message.content,
                'input_tokens': response.usage.prompt_tokens,
                'output_tokens': response.usage.completion_tokens,
                'total_tokens': response.usage.total_tokens
            }
        except Exception as e:
            return {
                'success': False,
                'text': None,
                'error': str(e),
                'input_tokens': 0,
                'output_tokens': 0,
                'total_tokens': 0
            }
    
    def generate_code(self, task, docs_content, format_name):
        """Generate code using configured model"""
        
        prompt = f"""You are helping test BookClub API integration.

API Configuration:
- Base URL: {API_BASE_URL}
- Your API Key: Available as API_KEY variable (value: {API_KEY})

API Documentation ({format_name} format):
{docs_content}

Task: {task['prompt']}

Generate Python code that uses the requests library to accomplish this task.
Your code should:
1. Use the BookClub API with proper authentication (Bearer token)
2. Store the final result in a variable called 'result'
3. Be executable as-is (no placeholders)
4. Include proper error handling with try/except

Respond with ONLY the Python code, nothing else."""

        # Call appropriate model
        if self.use_local:
            gen_result = self.call_ollama(prompt)
        elif self.use_openai:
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
                'error': gen_result.get('error')
            }
        
        # Extract code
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
            'output_tokens': gen_result['output_tokens']
        }
    
    def analyze_code(self, code):
        """Analyze generated code for error handling"""
        if not code:
            return {
                'has_try_except': False,
                'has_status_check': False,
                'has_auth_header': False,
                'lines_of_code': 0
            }
        
        code_lower = code.lower()
        
        return {
            'has_try_except': 'try:' in code and 'except' in code,
            'has_status_check': 'status_code' in code_lower or 'response.ok' in code_lower,
            'has_auth_header': 'authorization' in code_lower and 'bearer' in code_lower,
            'lines_of_code': len([l for l in code.split('\n') if l.strip() and not l.strip().startswith('#')])
        }
    
    def execute_code(self, code, task):
        """Execute generated code and verify result"""
        try:
            exec_globals = {
                'requests': requests,
                'API_KEY': API_KEY,
                'API_BASE_URL': API_BASE_URL,
                'result': None,
                'json': json,
                'time': time
            }
            
            exec(code, exec_globals)
            result = exec_globals.get('result')
            
            # Verify result
            passed = self.verify_result(task['verification'], result)
            
            return {
                'success': True,
                'passed': passed,
                'result': result,
                'result_type': type(result).__name__ if result is not None else 'None'
            }
        except Exception as e:
            return {
                'success': False,
                'passed': False,
                'error': str(e),
                'error_type': type(e).__name__
            }
    
    def verify_result(self, verification, result):
        """Verify the API call produced expected outcome"""
        check_type = verification.get('check')
        headers = {'Authorization': f'Bearer {API_KEY}'}
        
        try:
            if check_type == 'returns_list':
                return isinstance(result, list) and len(result) >= verification.get('min_items', 0)
            
            elif check_type == 'book_exists':
                # Check if book was created
                if not result or not isinstance(result, dict):
                    return False
                return 'book_id' in result or 'title' in result
            
            elif check_type == 'discussion_exists':
                # Check if discussion was created
                if not result or not isinstance(result, dict):
                    return False
                return 'discussion_id' in result
            
            elif check_type == 'note_exists':
                # Check if note was created/updated
                if not result or not isinstance(result, dict):
                    return False
                return 'note_id' in result or 'created_at' in result
            
            elif check_type == 'poll_exists':
                # Check if poll was created
                if not result or not isinstance(result, dict):
                    return False
                return 'poll_id' in result
            
            return False
        except Exception as e:
            print(f"  ⚠️  Verification error ({check_type}): {str(e)}")
            return False
    
    def run_test(self, test_format=None):
        """Run complete test"""
        
        print("\n" + "="*70)
        print("BOOKCLUB API FORMAT COMPARISON TEST")
        print("="*70)
        print(f"Started: {datetime.now().isoformat()}")
        print(f"Model: {self.model_name} ({self.provider})")
        print(f"API: {API_BASE_URL}")
        print(f"Runs per format: {self.runs_per_format}")
        print()
        
        # Check if API is running
        print("Checking API availability...")
        try:
            response = requests.get(f"{API_BASE_URL.replace('/v1', '')}/v1/health", timeout=2)
            if response.status_code == 200:
                print("✓ BookClub API is running\n")
            else:
                print(f"⚠️  API returned {response.status_code}\n")
        except:
            print("❌ Cannot connect to BookClub API!")
            print("Start it with: python bookclub_api_server.py")
            return
        
        # Step 1: Token efficiency
        print("="*70)
        print("STEP 1: DOCUMENTATION TOKEN COUNTS")
        print("="*70)
        print()
        
        for format_name, data in self.formats.items():
            print(f"{format_name:10s}  {data['tokens']:5d} tokens")
        
        # Filter formats if specific format requested
        formats_to_test = self.formats
        if test_format:
            if test_format in self.formats:
                formats_to_test = {test_format: self.formats[test_format]}
                print(f"\nTesting ONLY: {test_format}")
            else:
                print(f"\n❌ Format '{test_format}' not found!")
                print(f"Available: {', '.join(self.formats.keys())}")
                return
        
        # Step 2: Code generation
        print(f"\n{'='*70}")
        print("STEP 2: CODE GENERATION & EXECUTION")
        print("="*70)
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
                        print(f"❌ Generation failed: {gen_result.get('error', 'unknown')}")
                        continue
                    
                    # Analyze code
                    analysis = self.analyze_code(gen_result['code'])
                    
                    # Execute code
                    exec_result = self.execute_code(gen_result['code'], task)
                    
                    # Save result
                    all_results.append({
                        'timestamp': datetime.now().isoformat(),
                        'format': format_name,
                        'model': self.model_name,
                        'provider': self.provider,
                        'task_id': task['task_id'],
                        'complexity': task['complexity'],
                        'run': run,
                        'has_error_handling': analysis['has_try_except'],
                        'execution_success': exec_result['success'],
                        'verification_passed': exec_result['passed'],
                        'input_tokens': gen_result['input_tokens'],
                        'output_tokens': gen_result['output_tokens'],
                        'code_hash': gen_result['hash'],
                        'generated_code': gen_result['code'],
                        'execution_error': exec_result.get('error')
                    })
                    
                    # Status
                    if exec_result['passed']:
                        print(f"✓")
                    elif exec_result['success']:
                        print(f"✗ (executed but verification failed)")
                    else:
                        error_msg = exec_result.get('error', 'unknown')[:50]
                        print(f"✗ ({error_msg}...)")
                    
                    # Rate limiting
                    time.sleep(0.5)
        
        # Final results
        print(f"\n{'='*70}")
        print("FINAL RESULTS")
        print("="*70)
        print()
        
        # Calculate stats
        format_stats = {}
        for format_name in formats_to_test.keys():
            format_data = [r for r in all_results if r['format'] == format_name]
            
            if format_data:
                format_stats[format_name] = {
                    'error_handling_rate': sum(r['has_error_handling'] for r in format_data) / len(format_data),
                    'execution_rate': sum(r['execution_success'] for r in format_data) / len(format_data),
                    'pass_rate': sum(r['verification_passed'] for r in format_data) / len(format_data),
                    'tokens': self.formats[format_name]['tokens']
                }
        
        print(f"{'Format':<12s} {'Tokens':<10s} {'Error Handling':<15s} {'Pass Rate':<15s}")
        print("-" * 70)
        
        for name in formats_to_test.keys():
            if name in format_stats:
                stats = format_stats[name]
                print(f"{name:<12s} {stats['tokens']:<10d} {stats['error_handling_rate']*100:>6.0f}%        {stats['pass_rate']*100:>6.0f}%")
        
        # Determine winner
        if len(format_stats) > 1:
            print(f"\n{'='*70}")
            print("WINNER ANALYSIS")
            print("="*70)
            
            # Find baseline (highest token count)
            baseline_tokens = max(s['tokens'] for s in format_stats.values())
            
            print(f"\nToken Efficiency (vs baseline of {baseline_tokens} tokens):")
            for name in sorted(format_stats.keys(), key=lambda x: format_stats[x]['tokens']):
                stats = format_stats[name]
                reduction = (baseline_tokens - stats['tokens']) / baseline_tokens * 100
                print(f"  {name:<12s} {stats['tokens']:>5d} tokens ({reduction:>5.1f}% reduction)")
            
            print(f"\nCode Quality (error handling × pass rate):")
            for name in sorted(format_stats.keys(), 
                             key=lambda x: format_stats[x]['error_handling_rate'] * format_stats[x]['pass_rate'],
                             reverse=True):
                stats = format_stats[name]
                quality = stats['error_handling_rate'] * stats['pass_rate']
                print(f"  {name:<12s} {quality*100:>5.1f}%")
            
            # Overall winner (balanced score)
            best_score = 0
            best_format = None
            
            print(f"\nBalanced Score (token efficiency × code quality):")
            for name, stats in format_stats.items():
                token_efficiency = 1 - (stats['tokens'] - baseline_tokens) / baseline_tokens
                code_quality = stats['error_handling_rate'] * stats['pass_rate']
                score = token_efficiency * code_quality
                
                print(f"  {name:<12s} {score:.3f}")
                
                if score > best_score:
                    best_score = score
                    best_format = name
            
            print(f"\n🏆 Overall Winner: {best_format} (score: {best_score:.3f})")
        
        # Save results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        results_file = self.script_dir / 'results' / f'bookclub_format_test_{self.provider}_{timestamp}.json'
        
        with open(results_file, 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'model': self.model_name,
                'provider': self.provider,
                'api': 'BookClub',
                'format_stats': format_stats,
                'all_results': all_results,
                'winner': best_format if len(format_stats) > 1 else list(format_stats.keys())[0],
                'best_score': best_score if len(format_stats) > 1 else 0
            }, f, indent=2)
        
        print(f"\n✅ Results saved to: {results_file}")
        print(f"\n{'='*70}")
        print("TEST COMPLETE")
        print("="*70)

def main():
    parser = argparse.ArgumentParser(description='Test API documentation formats with BookClub API')
    parser.add_argument('--local', action='store_true', help='Use local Ollama model')
    parser.add_argument('--anthropic', action='store_true', help='Use Anthropic Claude model')
    parser.add_argument('--openai', action='store_true', help='Use OpenAI GPT model')
    parser.add_argument('--model', help='Model name (default: qwen2.5-coder:7b for local, claude-sonnet-4 for anthropic, gpt-4o for openai)')
    parser.add_argument('--format', help='Test only specific format (OPENAPI, YAML, TOON, DON, MARKDOWN)')
    parser.add_argument('--runs', type=int, default=10, help='Runs per format (default: 10)')
    
    args = parser.parse_args()
    
    # Determine provider
    if args.openai:
        use_local = False
        use_openai = True
        if not os.getenv('OPENAI_API_KEY'):
            print("❌ OPENAI_API_KEY not found in environment")
            print("Set it in .env file or export OPENAI_API_KEY=your_key")
            return
    elif args.anthropic:
        use_local = False
        use_openai = False
        if not os.getenv('ANTHROPIC_API_KEY'):
            print("❌ ANTHROPIC_API_KEY not found in environment")
            print("Set it in .env file or export ANTHROPIC_API_KEY=your_key")
            return
    else:
        # Default to local
        use_local = True
        use_openai = False
        # Check if Ollama is running
        try:
            response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
            if response.status_code != 200:
                print("❌ Ollama is not responding")
                return
        except:
            print("❌ Ollama is not running!")
            print("Start it with: ollama serve")
            return
    
    # Run test
    tester = BookClubFormatTester(
        use_local=use_local,
        use_openai=use_openai,
        model_name=args.model,
        runs_per_format=args.runs
    )
    tester.run_test(test_format=args.format)

if __name__ == '__main__':
    main()