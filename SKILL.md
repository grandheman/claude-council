---
name: council
description: >
  Get second opinions from competing AI models via OpenRouter, without leaving Claude Code.
  Covers coding, debugging, architecture, research, project planning, marketing, and monetization.
  Trigger phrases - "get a second opinion", "ask Gemini", "ask DeepSeek", "consult the council",
  "/council", "what would [model] say", "update-council", or when asked to consult another AI
  on any topic — technical or business. Uses council_config.json for routing and council.py for execution.
user-invocable: true
---

# Council - Multi-Model Second Opinions

Consult competing AI models from inside Claude Code.

## Setup
Requires `OPENROUTER_API_KEY` in environment or project `.env`.

## Script Location
The council script and config live in the skill's own directory. **Always use absolute paths** when invoking. Determine the skill directory dynamically:
- **Script:** `<skill-dir>/council.py` (where `<skill-dir>` is the directory containing this SKILL.md)
- **Config:** `<skill-dir>/council_config.json`

To find the skill directory, use the path from the skill loading context. Example:
```bash
python "<skill-dir>/council.py" --problem "..." [other flags]
```

## Invocation Modes

### 1. Single Opinion (Auto-routed)
When the user asks for a second opinion without naming a model.
**Workflow:**
1. Analyze the current conversation context. **You (Claude) decide the category** — don't rely solely on keyword matching. Consider the full problem context to pick the right category from: `bug_fix`, `frontend`, `architecture`, `coding`, `brainstorming`, `research`, `planning`, `marketing`, `monetization`, `general`.
2. Run the Python script with `--problem` and `--code`/`--tried` flags, and `--task <category>` to pass your classification.
3. **Play back the plan before executing:**
   > Council Plan: [Task summary] -> [Model ID] [[Category]]
4. Wait for user confirmation, then run the Python script.

### 2. Fan-Out (Multi-Model)
When the user says "ask everyone", "ask all models", "fan out", or you want broader consensus.
**Workflow:**
1. Run the script with `--fan-out` flag. This queries all models in the `fan_out` config array in parallel (via threads) and returns every response with a comparison summary.
2. **Play back the plan before executing:**
   > Council Fan-Out: [Task summary] -> [Model1, Model2, Model3]
3. Wait for user confirmation, then run the Python script.

### 3. Named Model
When the user names a specific model (e.g., "ask Gemini", "what would GPT say").
**Workflow:**
1. Map the user's name to the OpenRouter model ID from the config.
2. Run the script with `--model <model-id>` to override auto-routing.

### 4. "Update Council" (Self-Maintenance)
When the user asks to "update council" or "refresh models".
**Workflow:**
1. Query the OpenRouter models endpoint (`https://openrouter.ai/api/v1/models`) to get current available models and pricing.
2. Research performance benchmarks (SWE-Bench, LiveBench) for current top models.
3. Verify model IDs exist on OpenRouter before writing them to config.
4. Rewrite the `council_config.json` file with updated models.
5. Present a changelog to the user explaining why you swapped certain models.

## Categories
The script has 10 categories, each with a tailored system prompt: `bug_fix`, `frontend`, `architecture`, `coding`, `brainstorming`, `research`, `planning`, `marketing`, `monetization`, `general`.

**Claude should pick the category** based on full problem context, then pass it via `--task <category>`. The script's keyword classifier is a fallback — Claude's judgment is better for nuanced problems.

For non-code tasks (research, planning, marketing, monetization), use `--code` to pass relevant context instead of code — e.g., product descriptions, competitor info, or current strategy notes.

## Context Packaging
When sending context to another model via the script, include:
- The specific question or problem statement.
- For code tasks: relevant code snippets (**keep it focused** — specific functions/files, NOT the entire codebase). Use grep/read to extract the relevant 50-200 lines.
- For business tasks: relevant context (product description, target audience, constraints, current approach).
- What approaches have already been tried.
- What kind of answer is needed (diagnosis, code fix, strategy, pricing model, etc.).
*Do NOT send the entire conversation history. Extract and summarize.*

## Cost Controls
- Default max tokens: 2000 (override with `--max-tokens`)
- Default timeout: 90s (override with `--timeout`)
- Fan-out multiplies cost by number of models — use judiciously on large contexts
- Token usage is reported in output for cost awareness

## Synthesis Rules
After receiving a response from the council terminal output:
1. **Present the raw response** clearly labeled with the model name.
2. **State agreement or disagreement** — don't just parrot the response.
3. **If disagreeing**, explain why with specific reasoning.
4. **If agreeing**, note any additions or refinements.
5. **For fan-out responses:**
   - Read the comparison summary first
   - Identify consensus points (where 2+ models agree)
   - Identify divergence points (where models disagree)
   - Note one thing the council suggested that you missed
   - Note one thing the council suggested that you believe is incorrect
   - Recommend the strongest approach with reasoning
6. **Execute the best approach** — You (Claude) remain the primary executor. Ask the user if you should implement the plan.
