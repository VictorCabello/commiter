import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Add the current directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from cli import main

class TestCLI(unittest.TestCase):

    @patch('cli.run_commiter')
    @patch('argparse.ArgumentParser.parse_args')
    def test_cli_dry_run(self, mock_parse_args, mock_run_commiter):
        # Setup mocks
        mock_parse_args.return_value = MagicMock(
            model="test-model",
            url="http://test-url",
            commit=False,
            dry_run=True
        )
        mock_run_commiter.return_value = "feat: test commit message"

        # Run CLI
        with patch('sys.stdout', new=MagicMock()) as mock_stdout:
            main()
            
        # Verify
        mock_run_commiter.assert_called_once_with(model_name="test-model", base_url="http://test-url")
        # Check if "Dry run" was printed (simplified)
        # In a real test we might check the actual output, but here we just want to see it doesn't crash

    @patch('cli.run_commiter')
    @patch('argparse.ArgumentParser.parse_args')
    @patch('subprocess.run')
    def test_cli_commit(self, mock_subprocess_run, mock_parse_args, mock_run_commiter):
        # Setup mocks
        mock_parse_args.return_value = MagicMock(
            model="test-model",
            url="http://test-url",
            commit=True,
            dry_run=False
        )
        mock_run_commiter.return_value = "feat: test commit message"

        # Run CLI
        with patch('sys.stdout', new=MagicMock()):
            main()
            
        # Verify
        mock_run_commiter.assert_called_once()
        mock_subprocess_run.assert_called_once_with(["git", "commit", "-m", "feat: test commit message"], check=True)

if __name__ == "__main__":
    unittest.main()
