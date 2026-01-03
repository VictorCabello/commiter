import unittest
from unittest.mock import patch, MagicMock
from commiter import orchestrator, State, MAX_FILES, MAX_DIFF_SIZE
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

class TestCommiterOrchestrator(unittest.TestCase):

    def test_no_staged_files(self):
        state: State = {
            "messages": [ToolMessage(content="", tool_call_id="1")],
            "staged_files": [],
            "file_descriptions": {},
            "total_diff_size": 0,
            "mode": "normal",
            "error": ""
        }
        result = orchestrator(state)
        self.assertEqual(result["error"], "No staged files found.")

    def test_too_many_files(self):
        files = "\n".join([f"file{i}.txt" for i in range(MAX_FILES + 1)])
        state: State = {
            "messages": [ToolMessage(content=files, tool_call_id="1")],
            "staged_files": [],
            "file_descriptions": {},
            "total_diff_size": 0,
            "mode": "normal",
            "error": ""
        }
        result = orchestrator(state)
        self.assertIn("Too many files changed", result["error"])

    def test_large_diff_mode_switch(self):
        state: State = {
            "messages": [],
            "staged_files": ["file1.txt"],
            "file_descriptions": {},
            "total_diff_size": MAX_DIFF_SIZE + 1,
            "mode": "normal",
            "error": ""
        }
        result = orchestrator(state)
        self.assertEqual(result["mode"], "filenames_only")

    def test_normal_flow_request_description(self):
        state: State = {
            "messages": [],
            "staged_files": ["file1.txt"],
            "file_descriptions": {},
            "total_diff_size": 0,
            "mode": "normal",
            "error": ""
        }
        result = orchestrator(state)
        self.assertIn("Please describe the changes in file1.txt", result["messages"][0].content)

if __name__ == "__main__":
    unittest.main()
