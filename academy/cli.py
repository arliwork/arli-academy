#!/usr/bin/env python3
"""
ARLI Academy CLI — Command-line interface for the meta-harness.

Usage:
    arli-academy list                          List all levels
    arli-academy spec <level>                  Show level specification
    arli-academy test <level> <trainee.py>     Evaluate trainee implementation
    arli-academy test-all <trainee_dir>        Run all levels
    arli-academy cert <level>                  Show certification status
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Add project root to path for direct execution
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from academy.harness import Harness


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arli-academy",
        description="ARLI Academy — harness for training AI agent harnesses",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # list
    sub.add_parser("list", help="List all available levels")

    # spec
    spec_p = sub.add_parser("spec", help="Show level specification")
    spec_p.add_argument("level", type=int, help="Level number (1-12)")

    # test
    test_p = sub.add_parser("test", help="Evaluate a trainee implementation")
    test_p.add_argument("level", type=int, help="Level number")
    test_p.add_argument("trainee", type=str, help="Path to trainee Python module")

    # test-all
    tall = sub.add_parser("test-all", help="Evaluate all levels")
    tall.add_argument("trainee_dir", type=str, help="Directory with trainee_level_*.py files")

    # cert
    cert_p = sub.add_parser("cert", help="Show certification status")
    cert_p.add_argument("level", type=int, help="Level number")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    harness = Harness()
    harness.discover_levels()

    if args.command == "list":
        levels = harness.list_levels()
        if not levels:
            print("No levels found. Did you build the level modules?")
            return

        print(f"\n{'='*60}")
        print("  ARLI Academy — Available Levels")
        print(f"{'='*60}\n")
        for lvl in levels:
            prereq = f" (requires: {', '.join(map(str, lvl['prerequisites']))})" if lvl['prerequisites'] else ""
            print(f"  Level {lvl['number']:2d}: {lvl['name']}{prereq}")
            print(f"           {lvl['description']}\n")

    elif args.command == "spec":
        print(harness.print_level_spec(args.level))

    elif args.command == "test":
        print(f"\n🔍 Evaluating Level {args.level} against: {args.trainee}\n")
        result = harness.evaluate_level(args.level, args.trainee)

        # Results
        print(f"{'─'*60}")
        print(f"  Level {result.level}: {result.level_name}")
        print(f"{'─'*60}")
        print(f"  Score: {result.total_score:.1f}/100")
        print(f"  Status: {'✅ PASSED' if result.passed else '❌ FAILED'}")
        print(f"  Certification Ready: {'🎓 YES' if result.certification_ready else '📝 Not yet (need 80+)'}")
        print(f"{'─'*60}\n")

        for tr in result.test_results:
            icon = "✅" if tr.passed else "❌"
            print(f"  {icon} {tr.name}: {tr.message}")

        print(f"\n{result.feedback}\n")

    elif args.command == "test-all":
        results = harness.run_all_levels(args.trainee_dir)
        if not results:
            print("No trainee files found.")
            return

        print(f"\n{'='*60}")
        print("  ARLI Academy — Full Evaluation")
        print(f"{'='*60}\n")

        total = 0
        for r in results:
            icon = "✅" if r.passed else "❌"
            print(f"  {icon} Level {r.level:2d}: {r.total_score:5.1f}% — {r.level_name}")
            total += r.total_score

        avg = total / len(results) if results else 0
        print(f"\n{'─'*60}")
        print(f"  Average: {avg:.1f}% across {len(results)} levels")
        print(f"{'─'*60}\n")

    elif args.command == "cert":
        print(f"\n  Certification for Level {args.level} is tracked in:")
        print(f"  ~/.arli-academy/certs/level_{args.level:02d}.json")
        print(f"  Run 'arli-academy test {args.level} <trainee.py>' to evaluate.\n")


if __name__ == "__main__":
    main()
