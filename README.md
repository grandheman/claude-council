# Council - Multi-Model Second Opinions for Claude Code

Get second opinions from competing AI models (GPT, Gemini, DeepSeek) without leaving Claude Code. Ask about code, architecture, business strategy, marketing, monetization — anything.

## Why?

Claude is great, but every model has blind spots. Council lets you break out of the single-model echo chamber by querying other AI models through [OpenRouter](https://openrouter.ai), right from your Claude Code session. Claude synthesizes the responses — agreeing, disagreeing, or combining the best ideas.

## Features

- **Auto-routing** — Classifies your problem (bug fix, architecture, marketing, etc.) and picks the best model
- **Fan-out** — Query all models in parallel for consensus
- **Named model** — Ask a specific model directly ("ask Gemini about...")
- **Self-maintaining** — Say "update council" and Claude researches current best models on OpenRouter
- **Cost-aware** — Token usage reported, configurable max tokens and timeouts
- **Zero dependencies** — Python stdlib only, no pip installs needed

## Quick Start

### 1. Get an OpenRouter API key

Go to [openrouter.ai/keys](https://openrouter.ai/keys), sign up, and create an API key.

### 2. Install

**Option A: Automated setup**
```bash
git clone https://github.com/grandheman/claude-council.git
cd claude-council
python setup.py
```

The setup script will:
- Prompt for your OpenRouter API key
- Validate it against the OpenRouter API
- Install files to `~/.claude/skills/council/`
- Run a smoke test

**Option B: Manual install**
```bash
# Clone
git clone https://github.com/grandheman/claude-council.git

# Copy to Claude Code skills directory
mkdir -p ~/.claude/skills/council
cp claude-council/SKILL.md claude-council/council.py claude-council/council_config.json ~/.claude/skills/council/

# Add your API key
echo "OPENROUTER_API_KEY=sk-or-your-key-here" > ~/.claude/skills/council/.env
```

### 3. Use it

In Claude Code, just say:

```
"Get a second opinion on this authentication approach"
"Ask Gemini about the best way to handle rate limiting"
"Consult the council on our pricing strategy"
"Ask everyone whether we should use PostgreSQL or MongoDB"
```

## Usage Modes

### Single Opinion (auto-routed)
> "Get a second opinion on [problem]"

Claude classifies your problem, picks the best model for the category, and queries it.

### Fan-Out (all models)
> "Ask everyone about [problem]"
> "Fan out on [question]"

Queries all configured models in parallel. Returns a comparison summary + individual responses.

### Named Model
> "Ask Gemini about [question]"
> "What would GPT say about [problem]"
> "Ask DeepSeek to review this code"

### Update Models
> "Update council"
> "Refresh the council models"

Claude researches current best models on OpenRouter and updates the config.

## Default Models

| Category | Model | Why |
|----------|-------|-----|
| Bug fixes, Coding | DeepSeek v3.2 | Strong at code analysis, cost-effective |
| Frontend, Brainstorming | Gemini 3 Flash | Fast, creative, good with UI |
| Architecture, Planning | GPT-4o | Strong reasoning, system design |
| Marketing, Monetization | GPT-4o | Business strategy strength |
| Research | Gemini 3 Flash | Broad knowledge, fast |

Models are configured in `council_config.json` and can be changed anytime.

## Categories

The skill supports 10 task categories, each with a tailored system prompt:

| Category | Prompt Focus |
|----------|-------------|
| `bug_fix` | Root cause, reproduction steps, test for the fix |
| `frontend` | Cross-browser, mobile, accessibility (WCAG 2.1 AA) |
| `architecture` | Scalability, security, maintenance trade-offs |
| `coding` | Clean implementation, edge cases, performance |
| `brainstorming` | 5-7 ideas ranked by impact, deep dive on top picks |
| `research` | Key findings, comparison, backed by specifics |
| `planning` | Phases, milestones, risks, what to do first |
| `marketing` | Channels, tactics, messaging, real-world examples |
| `monetization` | Pricing tiers, unit economics, comparable benchmarks |
| `general` | Direct diagnosis and recommendation |

## CLI Usage

You can also use the script directly from the command line:

```bash
# Auto-routed single opinion
python council.py --problem "How should I handle database migrations in a monorepo?"

# Specific category
python council.py --problem "My React component re-renders too often" --task frontend

# With code context
python council.py --problem "This function is slow" --code "$(cat slow_function.py)"

# Fan-out to all models
python council.py --fan-out --problem "Should we use REST or GraphQL?"

# Specific model
python council.py --model "google/gemini-3-flash-preview" --problem "Review this schema"

# Cost control
python council.py --problem "..." --max-tokens 500 --timeout 30
```

## Configuration

### council_config.json

```json
{
  "defaults": {
    "bug_fix": "deepseek/deepseek-v3.2",
    "frontend": "google/gemini-3-flash-preview",
    "architecture": "openai/gpt-4o",
    ...
  },
  "fan_out": [
    "deepseek/deepseek-v3.2",
    "google/gemini-3-flash-preview",
    "openai/gpt-4o"
  ],
  "categories": { ... }
}
```

Edit `defaults` to change which model handles each category. Edit `fan_out` to change which models are queried in parallel. Use any model ID from [OpenRouter's model list](https://openrouter.ai/models).

## Cost

Council uses OpenRouter, which bills per-token. Typical costs:

| Model | Input ($/1M tokens) | Output ($/1M tokens) |
|-------|---------------------|----------------------|
| DeepSeek v3.2 | ~$0.14 | ~$0.28 |
| Gemini 3 Flash | ~$0.10 | ~$0.40 |
| GPT-4o | ~$2.50 | ~$10.00 |

A typical single query costs $0.001-0.01. A fan-out costs 3x that. Token usage is shown in every response.

## Requirements

- Python 3.8+
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code)
- [OpenRouter API key](https://openrouter.ai/keys) (free tier available)

## License

MIT

## Credits

Built by [@grandheman](https://github.com/grandheman) with Claude Code. The council improved itself — [see how](https://github.com/grandheman/claude-council#meta).

### Meta

This skill was improved by its own council. We asked GPT-4o, Gemini 3 Flash, and DeepSeek v3.2 to review the skill and suggest improvements. Key changes from that review:
- Category-specific system prompts (10 tailored prompts instead of 4 generic ones)
- Token usage reporting and cost controls (`--max-tokens`, `--timeout`)
- Fan-out comparison summary table
- Improved synthesis rules (Claude must identify what the council caught that it missed)
- Removed hardcoded paths for portability
