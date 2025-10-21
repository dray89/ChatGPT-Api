"""
Convenient test runner script for OpenAI ChatGPT Integration

This script makes it easy to run different test scenarios without
manually editing config files.

Usage:
    python run_tests.py --scenario stateless
    python run_tests.py --scenario conversation
    python run_tests.py --scenario all
    python run_tests.py --scenario pytest
"""

import sys
import subprocess
import argparse
from pathlib import Path


def run_pytest():
    """Run pytest unit tests."""
    print("\n" + "="*80)
    print("Running Pytest Unit Tests")
    print("="*80 + "\n")

    result = subprocess.run(
        ["pytest", "test_open_ai_clean.py", "-v", "--tb=short"],
        capture_output=False
    )
    return result.returncode == 0


def run_integration_test(config_name, scenario_name):
    """Run an integration test with a specific config."""
    print("\n" + "="*80)
    print(f"Running Integration Test: {scenario_name}")
    print("="*80 + "\n")

    config_path = Path(f"test_configs/{config_name}.py")
    if not config_path.exists():
        print(f"❌ Config file not found: {config_path}")
        return False

    print(f"✓ Using config: {config_path}")
    print(f"✓ Check output in test_output/")
    print(f"\n⚠️  NOTE: This will use real API calls and consume tokens!")
    print(f"Press Ctrl+C to cancel, or Enter to continue...")

    try:
        input()
    except KeyboardInterrupt:
        print("\n\n❌ Test cancelled by user")
        return False

    # Would need to modify main script to accept config path argument
    # For now, just print instructions
    print(f"\nTo run this test:")
    print(f"1. Update config/config.py to use these settings:")
    print(f"   - Copy contents from {config_path}")
    print(f"2. Run: python open_ai_clean.py")
    print(f"3. Check output in test_output/")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Run OpenAI ChatGPT Integration Tests"
    )
    parser.add_argument(
        "--scenario",
        choices=[
            "pytest",
            "stateless",
            "conversation",
            "existing",
            "token_limit",
            "json_output",
            "csv_output",
            "all"
        ],
        default="pytest",
        help="Which test scenario to run"
    )

    args = parser.parse_args()

    scenarios = {
        "pytest": ("pytest", "Pytest Unit Tests"),
        "stateless": ("test_config_stateless", "Stateless Mode (Old API)"),
        "conversation": ("test_config_conversation", "Conversation Mode (New API)"),
        "existing": ("test_config_existing_conversation", "Existing Conversation"),
        "token_limit": ("test_config_token_limit", "Token Limit Testing"),
        "json_output": ("test_config_json_output", "JSON Output Format"),
        "csv_output": ("test_config_csv_output", "CSV Output Format"),
    }

    if args.scenario == "all":
        print("\n" + "="*80)
        print("Running All Tests")
        print("="*80)

        # Run pytest first
        if not run_pytest():
            print("\n❌ Pytest failed! Stopping.")
            return 1

        print("\n✓ All pytest tests passed!")
        print("\nIntegration tests require manual configuration.")
        print("Please run individual scenarios with:")
        print("  python run_tests.py --scenario <scenario_name>")
        return 0

    elif args.scenario == "pytest":
        success = run_pytest()
        return 0 if success else 1

    else:
        config_name, scenario_name = scenarios[args.scenario]
        success = run_integration_test(config_name, scenario_name)
        return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
