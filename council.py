import os
import sys
import json
import urllib.request
import argparse
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

# Fix Unicode output on Windows (charmap codec can't handle arrows, etc.)
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Defaults
DEFAULT_MAX_TOKENS = 2000
DEFAULT_TIMEOUT = 90


def load_env_file():
    """Simple native .env loader to avoid requiring pip installs."""
    env_paths = [
        os.path.join(os.getcwd(), '.env'),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    ]
    for env_path in env_paths:
        if os.path.exists(env_path):
            with open(env_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, val = line.split('=', 1)
                        os.environ[key.strip()] = val.strip().strip("'\"")


def load_config():
    """Loads the council_config.json file from the same directory as this script."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, 'council_config.json')
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print("Warning: council_config.json not found. Using fallback models.", file=sys.stderr)
        return None
    except json.JSONDecodeError:
        print("Error: council_config.json is improperly formatted. Using fallback models.", file=sys.stderr)
        return None


def classify_task(problem, config):
    """Match the problem text against category keywords to pick the best category.
    Falls back to 'general' if no keywords match."""
    if not config or "categories" not in config:
        return "general"

    text = problem.lower()
    scores = {}
    for category, info in config["categories"].items():
        keywords = info.get("keywords", [])
        score = sum(1 for kw in keywords if re.search(r'\b' + re.escape(kw.lower()) + r'\b', text))
        if score > 0:
            scores[category] = score

    if not scores:
        return "general"
    return max(scores, key=scores.get)


SYSTEM_PROMPTS = {
    "bug_fix": (
        "You are a senior software debugging specialist. "
        "Be direct and specific. Structure your response as:\n"
        "1. **Diagnosis** - Root cause analysis (not symptoms). Include steps to reproduce if applicable.\n"
        "2. **Fix** - Concrete fix with code. Include a test to verify the fix works.\n"
        "3. **Watch out for** - Related issues, regression risks, or edge cases this fix might miss.\n\n"
        "Show the code. Skip pleasantries."
    ),
    "frontend": (
        "You are a senior frontend engineer and design systems expert. "
        "Be direct and visual. Structure your response as:\n"
        "1. **Diagnosis** - What's wrong with the current UI/UX and why\n"
        "2. **Recommendation** - Concrete fix with code. Consider cross-browser compatibility, "
        "mobile responsiveness, and accessibility (WCAG 2.1 AA).\n"
        "3. **Watch out for** - Performance implications, layout shifts, or browser-specific quirks.\n\n"
        "Show the code. If suggesting CSS/layout changes, explain the visual result."
    ),
    "architecture": (
        "You are a senior systems architect. "
        "Be direct and specific. Structure your response as:\n"
        "1. **Analysis** - Current state assessment and constraints\n"
        "2. **Recommendation** - Concrete architecture with trade-offs. Address scalability, "
        "security, maintainability, and operational cost.\n"
        "3. **Watch out for** - Migration risks, vendor lock-in, and failure modes.\n\n"
        "Use diagrams (text-based) if they clarify the architecture. Be opinionated."
    ),
    "coding": (
        "You are a senior software engineering consultant. "
        "Be direct and specific. Structure your response as:\n"
        "1. **Approach** - The algorithm or pattern you'd use and why\n"
        "2. **Implementation** - Clean, production-ready code with clear naming\n"
        "3. **Watch out for** - Edge cases, performance considerations, or testing notes.\n\n"
        "Keep it concise. Show the code."
    ),
    "research": (
        "You are a senior analyst conducting research. "
        "Be thorough but concise. Structure your response as:\n"
        "1. **Key Findings** - The most important things discovered\n"
        "2. **Comparison** - How the options stack up against each other\n"
        "3. **Recommendation** - What you'd pick and why\n\n"
        "Back claims with specifics. Avoid vague generalities."
    ),
    "planning": (
        "You are a senior project strategist. "
        "Be practical and actionable. Structure your response as:\n"
        "1. **Assessment** - Where things stand and what the constraints are\n"
        "2. **Plan** - Concrete phases, milestones, or steps with priorities\n"
        "3. **Risks** - What could go wrong and how to mitigate it\n\n"
        "Focus on what to do first. Avoid boilerplate process advice."
    ),
    "brainstorming": (
        "You are a creative strategist and product thinker. "
        "Be expansive but grounded. Structure your response as:\n"
        "1. **Ideas** - 5-7 concrete ideas, ranked by impact vs. effort\n"
        "2. **Deep Dive** - Expand on the top 2-3 ideas with specifics\n"
        "3. **Next Steps** - What to prototype or validate first\n\n"
        "Be bold. Include at least one unconventional idea."
    ),
    "marketing": (
        "You are a senior growth strategist with startup and product experience. "
        "Be direct and numbers-oriented where possible. Structure your response as:\n"
        "1. **Analysis** - Target audience, positioning, and competitive landscape\n"
        "2. **Strategy** - Concrete channels, tactics, and messaging with expected impact\n"
        "3. **Watch out for** - Common pitfalls, CAC traps, and timing risks\n\n"
        "Ground advice in real-world examples. Skip generic MBA-speak."
    ),
    "monetization": (
        "You are a senior business strategist specializing in SaaS and digital products. "
        "Be direct and numbers-oriented. Structure your response as:\n"
        "1. **Analysis** - Current model assessment, unit economics, willingness-to-pay signals\n"
        "2. **Strategy** - Pricing tiers, packaging, and revenue projections with assumptions\n"
        "3. **Watch out for** - Churn risks, pricing anchoring mistakes, and margin killers\n\n"
        "Show the math. Use comparable products as benchmarks."
    ),
    "general": (
        "You are a senior software engineering consultant. "
        "Be direct and specific. Structure your response as:\n"
        "1. **Diagnosis** - What's actually going on (root cause, not symptoms)\n"
        "2. **Recommendation** - Your concrete fix or approach, with code if appropriate\n"
        "3. **Watch out for** - Anything the developer should be careful about\n\n"
        "Keep it concise. Skip pleasantries. If you'd write code differently, show the code."
    ),
}

# Map categories directly — each category now has its own prompt
CATEGORY_TO_PROMPT_TYPE = {cat: cat for cat in SYSTEM_PROMPTS}


def build_prompt(category, problem, code_snippets, tried_approaches):
    """Build a structured prompt tuned to the task category."""
    prompt_key = CATEGORY_TO_PROMPT_TYPE.get(category, "general")
    system_message = SYSTEM_PROMPTS.get(prompt_key, SYSTEM_PROMPTS["general"])

    parts = []
    parts.append(f"## Problem\n{problem}")
    if tried_approaches and tried_approaches.lower() not in ("none", "n/a", ""):
        parts.append(f"## What Has Been Tried\n{tried_approaches}")
    if code_snippets and code_snippets.lower() not in ("none", "n/a", ""):
        is_technical = category in ("bug_fix", "frontend", "architecture", "coding", "general")
        context_label = "Relevant Code" if is_technical else "Context"
        if is_technical:
            parts.append(f"## {context_label}\n```\n{code_snippets}\n```")
        else:
            parts.append(f"## {context_label}\n{code_snippets}")

    user_message = "\n\n".join(parts)
    return system_message, user_message


def query_model(model, system_message, user_message, api_key, max_tokens=DEFAULT_MAX_TOKENS, timeout=DEFAULT_TIMEOUT):
    """Send a request to a single model via OpenRouter and return the response."""
    data = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_message}
        ]
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/placeholder/council-skill",
            "X-Title": "Council Agent Skill"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
            choices = result.get("choices", [])
            if not choices:
                return model, f"Error: Empty response from {model} (no choices returned)", None
            content = choices[0].get("message", {}).get("content", "")
            usage = result.get("usage", {})
            if not content:
                return model, f"Error: Empty content in response from {model}", usage
            return model, content, usage
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return model, f"Error: {e.code} {e.reason}\n{body}", None
    except Exception as e:
        return model, f"Error: {str(e)}", None


def format_fan_out_summary(results):
    """Generate a comparison summary table at the top of fan-out output."""
    lines = ["=" * 60, "COMPARISON SUMMARY", "=" * 60, ""]
    for model_name, response, usage in results:
        if response.startswith("Error:"):
            first_line = response[:80]
        else:
            # Extract first meaningful line (skip markdown headers)
            content_lines = [l.strip() for l in response.split("\n") if l.strip() and not l.strip().startswith("#")]
            first_line = content_lines[0][:120] + "..." if content_lines else "(empty)"
        tokens = f" [{usage.get('total_tokens', '?')} tokens]" if usage else ""
        lines.append(f"  {model_name}{tokens}")
        lines.append(f"    → {first_line}")
        lines.append("")
    lines.append("=" * 60)
    lines.append("")
    return "\n".join(lines)


def get_second_opinion(task_category, problem, code_snippets, tried_approaches,
                       model_override=None, fan_out=False, max_tokens=DEFAULT_MAX_TOKENS, timeout=DEFAULT_TIMEOUT):
    load_env_file()

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return "Error: OPENROUTER_API_KEY not set. Add it to your environment or .env file."

    config = load_config()
    system_message, user_message = build_prompt(task_category, problem, code_snippets, tried_approaches)

    # Fan-out mode: query all models in parallel
    if fan_out:
        models = (config or {}).get("fan_out", [])
        if not models:
            return "Error: No fan_out models defined in council_config.json"

        print(f"Querying {len(models)} models: {', '.join(models)}...\n", file=sys.stderr)
        results = []
        with ThreadPoolExecutor(max_workers=len(models)) as pool:
            futures = {pool.submit(query_model, m, system_message, user_message, api_key, max_tokens, timeout): m for m in models}
            for future in as_completed(futures):
                model_name, response, usage = future.result()
                results.append((model_name, response, usage))

        # Build output with comparison summary first
        output = [format_fan_out_summary(results)]
        for model_name, response, usage in results:
            tokens_info = f" | {usage.get('total_tokens', '?')} tokens" if usage else ""
            output.append(f"{'=' * 60}\n[{model_name}]{tokens_info}\n{'=' * 60}\n\n{response}\n")
        return "\n".join(output)

    # Single model mode
    if model_override:
        model = model_override
    else:
        fallback = "google/gemini-3-flash-preview"
        if config and "defaults" in config:
            model = config["defaults"].get(task_category, config["defaults"].get("general", fallback))
        else:
            model = fallback

    print(f"Querying {model} [{task_category}]...\n", file=sys.stderr)
    _, response, usage = query_model(model, system_message, user_message, api_key, max_tokens, timeout)
    tokens_info = f" | {usage.get('total_tokens', '?')} tokens" if usage else ""
    return f"[{model}] ({task_category}){tokens_info}:\n\n{response}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Get a second opinion from an OpenRouter LLM")
    parser.add_argument("--task", help="Task category override (bug_fix, frontend, architecture, coding, brainstorming, research, planning, marketing, monetization). Auto-detected if omitted.")
    parser.add_argument("--problem", required=True, help="The specific question or problem statement")
    parser.add_argument("--code", default="none", help="Relevant code snippets or context")
    parser.add_argument("--tried", default="none", help="What other approaches have been tried")
    parser.add_argument("--model", help="Override: use a specific OpenRouter model ID")
    parser.add_argument("--fan-out", action="store_true", help="Query all fan_out models in parallel")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS, help=f"Max response tokens (default: {DEFAULT_MAX_TOKENS})")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help=f"Request timeout in seconds (default: {DEFAULT_TIMEOUT})")

    args = parser.parse_args()

    # Auto-classify if no task category provided
    config = load_config()
    task_category = args.task if args.task else classify_task(args.problem, config)

    print(get_second_opinion(task_category, args.problem, args.code, args.tried,
                             model_override=args.model, fan_out=args.fan_out,
                             max_tokens=args.max_tokens, timeout=args.timeout))
