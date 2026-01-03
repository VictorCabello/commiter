#!/usr/bin/env python3
import argparse
import sys
import os

# Add the current directory to sys.path to ensure commiter can be imported
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from commiter import run_commiter, MODEL_NAME, OLLAMA_URL

def main():
    parser = argparse.ArgumentParser(description="Git Committer CLI - Generate commit messages using AI.")
    parser.add_argument("--model", type=str, default=MODEL_NAME, help=f"Ollama model name (default: {MODEL_NAME})")
    parser.add_argument("--url", type=str, default=OLLAMA_URL, help=f"Ollama base URL (default: {OLLAMA_URL})")
    parser.add_argument("--commit", action="store_true", help="Automatically commit with the generated message")
    parser.add_argument("--dry-run", action="store_true", help="Only show the message, don't do anything else")

    args = parser.parse_args()

    print(f"Using model: {args.model}")
    print(f"Ollama URL: {args.url}")
    print("Analyzing staged changes...")

    try:
        message = run_commiter(model_name=args.model, base_url=args.url)
        
        if message.startswith("Error:"):
            print(message)
            sys.exit(1)

        print("\n--- Generated Commit Message ---")
        print(message)
        print("--------------------------------\n")

        if args.dry_run:
            print("Dry run: No commit performed.")
            return

        if args.commit:
            import subprocess
            try:
                subprocess.run(["git", "commit", "-m", message], check=True)
                print("Successfully committed!")
            except subprocess.CalledProcessError as e:
                print(f"Error during commit: {e}")
                sys.exit(1)
        else:
            print("Tip: Use --commit to automatically commit with this message.")

    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
