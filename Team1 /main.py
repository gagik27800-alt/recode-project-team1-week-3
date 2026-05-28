import argparse
import sys
from validator import validate_csv
from replay import replay_session
from scanner import interactive_scanning_mode
from reports import show_summary, show_recent_scans, show_runs, lookup_code, compare_runs
from session import reset_session, set_active_run, clear_active_run, get_active_run, list_runs
from exporter import export_evidence_bundle
from config import load_rules, get_allowed_categories, DEFAULT_CONFIG_PATH
from ui import launch_ui
from reports import show_summary, show_recent_scans, show_runs, lookup_code, compare_runs
def main():
    parser = argparse.ArgumentParser(description="Concert Ticket Scanner System")

    parser.add_argument("--file", type=str, default="dataset.csv", help="Path to CSV")
    parser.add_argument("--rules", type=str, default=DEFAULT_CONFIG_PATH, help="Path to JSON config")

    subparsers = parser.add_subparsers(dest="mode")
    subparsers.add_parser("mode1")
    subparsers.add_parser("mode2")
    subparsers.add_parser("mode3")

    args = parser.parse_args()

    # --- Load Rules ---
    rules_config = None
    try:
        rules_config = load_rules(args.rules)
        config_categories = get_allowed_categories(rules_config)
    except Exception:
        config_categories = None

    # --- Load CSV ---
    try:
        df = validate_csv(args.file, extra_categories=config_categories)
    except ValueError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    # --- Logic Routing ---
    if args.mode == "mode1":
        interactive_scanning_mode(df, args.file, rules_config)
    elif args.mode == "mode2":
        show_summary(args.file)
    elif args.mode == "mode3":
        reset_session()
    else:
        while True:
            print("\n--- TICKET SYSTEM CONTROL PANEL ---")
            print("1) Entry Scanning Mode")
            print("2) View Session Summary")
            print("3) View Recent Scan History (Detailed)")
            print("4) Reset Session Data")
            print("5) Manage Runs")
            print("6) Lookup Code")
            print("7) Compare Runs")
            print("8) Export Evidence Bundle")
            print("9) Replay Session")
            print("10) Launch GUI Scanner")
            print("11) Exit")

            choice = input("\nSelect mode (1-11): ").strip()

            if choice == "1":
                session = interactive_scanning_mode(df, args.file, rules_config)
                print(f"\nSession ended. Batch scans: {len(session)}")
            elif choice == "2":
                show_summary(args.file)
            elif choice == "3":
                try:
                    count = input("How many scans to show? (default 5): ").strip()
                    n = int(count) if count else 5
                    show_recent_scans(n)
                except ValueError:
                    print("[!] Please enter a valid number.")
            elif choice == "4":
                reset_session()
                print("[OK] Session data reset.")
            elif choice == "5":
                show_runs()
                print("\na) Switch/create run   b) Clear active run   [enter] Back")
                sub = input("Choice: ").strip().lower()
                if sub == "a":
                    name = input("Run name (alphanumeric, no spaces): ").strip()
                    if name:
                        set_active_run(name)
                        print(f"[OK] Active run set to '{name}'. New scans will go here.")
                elif sub == "b":
                    clear_active_run()
                    print("[OK] Active run cleared. Scans will go to default session.")
            elif choice == "6":
                code = input("Enter code to look up: ").strip()
                if code:
                    lookup_code(code)
            elif choice == "7":
                runs = list_runs()
                if len(runs) < 2:
                    print("[!] Need at least two named runs to compare.")
                else:
                    print(f"  Available runs: {', '.join(runs)}")
                    a = input("  First run (or 'default'): ").strip()
                    b = input("  Second run (or 'default'): ").strip()
                    if a and b:
                        compare_runs(a, b)
            elif choice == "8":
                path = export_evidence_bundle(args.file, args.rules)
                print(f"[OK] Evidence bundle exported to: {path}")
            elif choice == "9":
                runs = ["default"] + list_runs()
                print(f"  Available runs: {', '.join(runs)}")
                name = input("  Run to replay (or 'default'): ").strip() or "default"
                fast = input("  Step-by-step? [Y/n]: ").strip().lower()
                replay_session(name, step=fast != "n")
            elif choice == "10":
                launch_ui(df, rules_config)
            elif choice == "11":
                print("Shutting down system...")
                break


if __name__ == "__main__":
    main()