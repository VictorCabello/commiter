# Commiter

Commiter is an AI-powered git commit message generator that uses LangGraph and Ollama to analyze your staged changes and generate professional, concise commit messages following the [Conventional Commits](https://www.conventionalcommits.org/) format.

## Features

- **AI-Powered**: Uses Ollama (default: `llama3.3`) to understand your code changes.
- **Conventional Commits**: Automatically generates messages in the `feat:`, `fix:`, `chore:`, etc., format.
- **Smart Analysis**: 
  - Summarizes small diffs.
  - Handles large diffs by switching to filename-only mode.
  - Prevents hallucinations by limiting the number of files analyzed.
- **CLI Interface**: Easy to use from the terminal.
- **Auto-Commit**: Optionally commit your changes directly from the tool.

## Prerequisites

- [Ollama](https://ollama.com/) installed and running.
- The `llama3.3` model pulled: `ollama pull llama3.3`.

## Installation

You can install Commiter in editable mode from the project root:

```bash
pip install -e commiter/
```

## Usage

### As an installed command

If you installed the project, you can use the `commiter-cli` command:

```bash
# Generate a message and show it
commiter-cli

# Generate and automatically commit
commiter-cli --commit

# Dry run (only show the message)
commiter-cli --dry-run
```

### Directly via script

You can also run the script directly:

```bash
python3 commiter/cli.py --commit
```

### Options

- `--model`: Specify a different Ollama model (default: `llama3.3`).
- `--url`: Specify a different Ollama base URL (default: `http://localhost:11434`).
- `--commit`: Automatically commit with the generated message.
- `--dry-run`: Only show the message, don't perform any action.

## Project Structure

- `commiter.py`: Core logic using LangGraph.
- `cli.py`: Command-line interface.
- `pyproject.toml`: Project metadata and dependencies.
- `test_commiter.py`: Unit tests for the core logic.
- `test_cli.py`: Unit tests for the CLI.
