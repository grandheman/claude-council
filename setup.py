#!/usr/bin/env python3
"""
Council Skill Setup Script
Guides users through setting up the Council skill for Claude Code.
"""
import os
import sys
import shutil
import urllib.request
import json

# Fix Unicode on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(SKILL_DIR, ".env")
CONFIG_FILE = os.path.join(SKILL_DIR, "council_config.json")

# Default install location
if sys.platform == "win32":
    DEFAULT_INSTALL = os.path.expandvars(r"%USERPROFILE%\.claude\skills\council")
else:
    DEFAULT_INSTALL = os.path.expanduser("~/.claude/skills/council")


def print_banner():
    print()
    print("=" * 50)
    print("  Council - Multi-Model Second Opinions")
    print("  Setup for Claude Code")
    print("=" * 50)
    print()


def check_python():
    v = sys.version_info
    if v.major < 3 or (v.major == 3 and v.minor < 8):
        print(f"[!] Python 3.8+ required. You have {v.major}.{v.minor}.{v.micro}")
        return False
    print(f"[+] Python {v.major}.{v.minor}.{v.micro} - OK")
    return True


def get_api_key():
    """Prompt user for OpenRouter API key."""
    # Check if already set
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r") as f:
            for line in f:
                if line.strip().startswith("OPENROUTER_API_KEY="):
                    existing = line.strip().split("=", 1)[1].strip("'\"")
                    if existing and not existing.startswith("your-"):
                        masked = existing[:10] + "..." + existing[-4:]
                        print(f"[+] Existing API key found: {masked}")
                        resp = input("    Keep this key? (Y/n): ").strip().lower()
                        if resp in ("", "y", "yes"):
                            return existing

    print()
    print("You need an OpenRouter API key to use Council.")
    print("  1. Go to https://openrouter.ai/keys")
    print("  2. Sign up or log in")
    print("  3. Create a new API key")
    print("  4. Paste it below")
    print()
    key = input("OpenRouter API Key: ").strip()

    if not key:
        print("[!] No key provided. You can add it later to .env")
        return None

    if not key.startswith("sk-or-"):
        print("[!] Warning: Key doesn't start with 'sk-or-'. Are you sure this is an OpenRouter key?")
        resp = input("    Continue anyway? (y/N): ").strip().lower()
        if resp not in ("y", "yes"):
            return None

    return key


def validate_key(key):
    """Test the API key against OpenRouter."""
    print("[*] Validating API key...", end=" ", flush=True)
    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/models",
            headers={"Authorization": f"Bearer {key}"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            model_count = len(data.get("data", []))
            print(f"OK ({model_count} models available)")
            return True
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("FAILED (invalid key)")
        else:
            print(f"FAILED ({e.code})")
        return False
    except Exception as e:
        print(f"FAILED ({e})")
        return False


def save_env(key):
    """Save the API key to .env file."""
    with open(ENV_FILE, "w") as f:
        f.write(f"OPENROUTER_API_KEY={key}\n")
    print(f"[+] API key saved to {ENV_FILE}")


def install_to_claude_skills():
    """Copy skill files to ~/.claude/skills/council/ if not already there."""
    if os.path.abspath(SKILL_DIR) == os.path.abspath(DEFAULT_INSTALL):
        print(f"[+] Already installed at {DEFAULT_INSTALL}")
        return

    print(f"\n[*] Install location: {DEFAULT_INSTALL}")
    resp = input("    Install skill to Claude Code? (Y/n): ").strip().lower()
    if resp not in ("", "y", "yes"):
        print("    Skipped. You can manually copy files later.")
        return

    os.makedirs(DEFAULT_INSTALL, exist_ok=True)

    files_to_copy = ["SKILL.md", "council.py", "council_config.json", ".gitignore"]
    for fname in files_to_copy:
        src = os.path.join(SKILL_DIR, fname)
        dst = os.path.join(DEFAULT_INSTALL, fname)
        if os.path.exists(src):
            shutil.copy2(src, dst)
            print(f"    Copied {fname}")

    # Copy .env only if it exists and destination doesn't already have one
    env_src = os.path.join(SKILL_DIR, ".env")
    env_dst = os.path.join(DEFAULT_INSTALL, ".env")
    if os.path.exists(env_src) and not os.path.exists(env_dst):
        shutil.copy2(env_src, env_dst)
        print("    Copied .env")
    elif os.path.exists(env_dst):
        print("    .env already exists at destination, skipping")

    print(f"[+] Installed to {DEFAULT_INSTALL}")


def run_smoke_test(key):
    """Run a quick test to make sure everything works."""
    print("\n[*] Running smoke test...", end=" ", flush=True)
    try:
        # Import and run
        sys.path.insert(0, SKILL_DIR)
        from council import get_second_opinion
        result = get_second_opinion("general", "What is 2+2?", "none", "none")
        if "Error:" in result:
            print(f"FAILED\n    {result}")
            return False
        print("OK")
        print(f"    Response preview: {result[:100]}...")
        return True
    except Exception as e:
        print(f"FAILED\n    {e}")
        return False


def main():
    print_banner()

    if not check_python():
        sys.exit(1)

    key = get_api_key()
    if key:
        if validate_key(key):
            save_env(key)
        else:
            print("[!] Key validation failed. Saving anyway - you can update it later.")
            save_env(key)

    # Check if running from the repo vs from the install location
    if os.path.abspath(SKILL_DIR) != os.path.abspath(DEFAULT_INSTALL):
        install_to_claude_skills()

    if key:
        run_smoke_test(key)

    print()
    print("=" * 50)
    print("  Setup complete!")
    print("=" * 50)
    print()
    print("Usage in Claude Code:")
    print('  "Ask the council about [topic]"')
    print('  "Get a second opinion on [problem]"')
    print('  "Ask Gemini about [question]"')
    print('  "/council [question]"')
    print()
    print("For more info, see README.md")
    print()


if __name__ == "__main__":
    main()
