import os
import subprocess
from typing import Annotated, List, TypedDict, Dict
from langchain_ollama import ChatOllama
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END, add_messages
from langgraph.prebuilt import ToolNode

# Configuration
MODEL_NAME = "llama3.2"
OLLAMA_URL = "http://localhost:11434"
MAX_FILES = 10
MAX_DIFF_SIZE = 10240  # 10KB

# Initialize LLM
llm = ChatOllama(model=MODEL_NAME, base_url=OLLAMA_URL)

# Define State
class State(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    staged_files: List[str]
    file_descriptions: Dict[str, str]
    total_diff_size: int
    mode: str  # 'normal' or 'filenames_only'
    error: str

# Define Tools
@tool
def git_status() -> str:
    """
    Get the list of staged files using git status --porcelain.
    """
    try:
        result = subprocess.run(['git', 'status', '--porcelain'], capture_output=True, text=True, check=True)
        # Filter for staged files (those starting with 'A', 'M', 'D', 'R', 'C')
        # Porcelain format: XY PATH
        # X is the status of the index, Y is the status of the work tree
        staged = []
        for line in result.stdout.splitlines():
            if line and len(line) > 3 and line[0] in 'AMDRC':
                staged.append(line[3:].strip())
        return "\n".join(staged)
    except subprocess.CalledProcessError as e:
        return f"Error running git status: {e.stderr}"

@tool
def git_diff(file_path: str) -> str:
    """
    Get the cached diff for a specific file.
    """
    try:
        result = subprocess.run(['git', 'diff', '--cached', file_path], capture_output=True, text=True, check=True)
        return result.stdout
    except subprocess.CalledProcessError as e:
        return f"Error running git diff for {file_path}: {e.stderr}"

tools = [git_status, git_diff]
tool_node = ToolNode(tools)

# Define Agents
def list_files_agent(state: State):
    """
    Agent that lists staged files.
    """
    messages = state["messages"]
    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(content="You are an agent that lists staged files using the git_status tool.")] + messages
    
    # We want to force the tool call if staged_files is empty
    if not messages:
        response = llm.bind_tools([git_status]).invoke([SystemMessage(content="You are an agent that lists staged files using the git_status tool.")])
        return {"messages": [response]}

    last_message = messages[-1]
    if isinstance(last_message, HumanMessage) or (isinstance(last_message, AIMessage) and not last_message.tool_calls):
        response = llm.bind_tools([git_status]).invoke(messages)
        return {"messages": [response]}
    return {"messages": []}

def description_agent(state: State):
    """
    Agent that generates a description for a file's diff.
    """
    messages = state["messages"]
    # The orchestrator will provide the file path in the last message
    response = llm.bind_tools([git_diff]).invoke(messages)
    return {"messages": [response]}

def orchestrator(state: State):
    """
    The orchestrator that coordinates the flow.
    """
    messages = state["messages"]
    staged_files = state.get("staged_files", [])
    file_descriptions = state.get("file_descriptions", {})
    total_diff_size = state.get("total_diff_size", 0)
    mode = state.get("mode", "normal")
    
    # 1. Check if we have staged files
    if not staged_files:
        # Check if the last message was a tool output from git_status
        if messages:
            last_message = messages[-1]
            # Check for ToolMessage (or similar)
            is_tool_output = hasattr(last_message, "tool_call_id") or (not isinstance(last_message, (HumanMessage, AIMessage, SystemMessage)))
            
            if is_tool_output:
                content = getattr(last_message, "content", "").strip()
                if not content:
                    return {"error": "No staged files found.", "messages": [AIMessage(content="No staged files found.")]}
                
                files = content.splitlines()
                if len(files) > MAX_FILES:
                    return {"error": f"Too many files changed ({len(files)}). I can't handle that amount of changes.", "messages": [AIMessage(content=f"Too many files changed ({len(files)}). I can't handle that amount of changes.")]}
                
                return {"staged_files": files}
            
            # If the last message was an AIMessage without tool calls, it means the LLM failed to call the tool
            if isinstance(last_message, AIMessage) and not last_message.tool_calls:
                return {"error": "LLM failed to list staged files. Please try again.", "messages": [AIMessage(content="LLM failed to list staged files.")]}
        
        # Avoid re-requesting if we already requested recently
        for m in reversed(messages[-3:]):
            if isinstance(m, HumanMessage) and "Please list the staged files" in m.content:
                 return {"error": "Stuck in a loop trying to list files.", "messages": [AIMessage(content="Stuck in a loop trying to list files.")]}

        return {"messages": [HumanMessage(content="Please list the staged files.")]}

    # 2. Iterate through files to get descriptions if in normal mode
    if mode == "normal":
        for file in staged_files:
            if file not in file_descriptions:
                # Check if we exceeded total diff size
                if total_diff_size > MAX_DIFF_SIZE:
                    return {"mode": "filenames_only", "messages": [AIMessage(content="Total diff size too large. Switching to filenames-only mode.")]}
                
                # Check if we are stuck in a loop for this specific file
                for m in reversed(messages[-3:]):
                    if isinstance(m, HumanMessage) and f"Please describe the changes in {file}" in m.content:
                        return {"error": f"Stuck in a loop trying to describe {file}.", "messages": [AIMessage(content=f"Stuck in a loop trying to describe {file}.")]}

                # Ask description_agent to describe this file
                return {"messages": [HumanMessage(content=f"Please describe the changes in {file}")]}

    # 3. If all files described or in filenames_only mode, generate commit message
    summary = ""
    if mode == "filenames_only":
        summary = "Files changed:\n" + "\n".join(staged_files)
    else:
        summary = "Changes description:\n"
        for file, desc in file_descriptions.items():
            summary += f"- {file}: {desc}\n"
    
    prompt = f"Based on the following changes, generate a concise and professional commit message following conventional commits format:\n\n{summary}"
    response = llm.invoke([SystemMessage(content="You are a commit message generator."), HumanMessage(content=prompt)])
    return {"messages": [response], "error": "DONE"} # Using error="DONE" as a signal to end

# Define State Update Logic (to be used in edges or nodes)
def process_tool_outputs(state: State):
    """
    Processes tool outputs to update staged_files, file_descriptions, and total_diff_size.
    """
    messages = state["messages"]
    if not messages:
        return {}
    last_message = messages[-1]
    
    # Check if it's a ToolMessage (or has tool_call_id)
    if hasattr(last_message, "tool_call_id"):
        # Find the corresponding AIMessage with the tool call
        tool_call_id = last_message.tool_call_id
        for m in reversed(messages[:-1]):
            if isinstance(m, AIMessage) and m.tool_calls:
                for tc in m.tool_calls:
                    if tc["id"] == tool_call_id:
                        if tc["name"] == "git_diff":
                            file_path = tc["args"].get("file_path")
                            if file_path:
                                diff_content = last_message.content or ""
                                diff_size = len(diff_content)
                                
                                new_descriptions = state.get("file_descriptions", {}).copy()
                                new_descriptions[file_path] = diff_content[:500] + "..." if len(diff_content) > 500 else diff_content
                                
                                return {
                                    "file_descriptions": new_descriptions,
                                    "total_diff_size": state.get("total_diff_size", 0) + diff_size
                                }
                        break
    return {}

# Define Graph
workflow = StateGraph(State)

workflow.add_node("orchestrator", orchestrator)
workflow.add_node("list_files", list_files_agent)
workflow.add_node("description_agent", description_agent)
workflow.add_node("tools", tool_node)
workflow.add_node("process_tools", process_tool_outputs)

workflow.set_entry_point("orchestrator")

def route_orchestrator(state: State):
    if state.get("error") == "DONE":
        return END
    if state.get("error"):
        return END
    
    staged_files = state.get("staged_files", [])
    if not staged_files:
        return "list_files"
    
    file_descriptions = state.get("file_descriptions", {})
    mode = state.get("mode", "normal")
    
    if mode == "normal":
        for file in staged_files:
            if file not in file_descriptions:
                return "description_agent"
    
    # If we reach here, we are ready to generate the commit message in the next orchestrator call
    return "orchestrator"

workflow.add_conditional_edges(
    "orchestrator",
    route_orchestrator,
    {
        "list_files": "list_files",
        "description_agent": "description_agent",
        "orchestrator": "orchestrator",
        END: END
    }
)

def route_tools(state: State):
    messages = state["messages"]
    if not messages:
        return "orchestrator"
    last_message = messages[-1]
    if last_message.tool_calls:
        return "tools"
    return "orchestrator"

workflow.add_conditional_edges("list_files", route_tools)
workflow.add_conditional_edges("description_agent", route_tools)

workflow.add_edge("tools", "process_tools")
workflow.add_edge("process_tools", "orchestrator")

# Compile
app = workflow.compile()

def run_commiter(model_name=MODEL_NAME, base_url=OLLAMA_URL):
    # Re-initialize LLM with provided config if different
    global llm
    llm = ChatOllama(model=model_name, base_url=base_url)
    
    initial_state = {
        "messages": [],
        "staged_files": [],
        "file_descriptions": {},
        "total_diff_size": 0,
        "mode": "normal",
        "error": ""
    }
    
    final_message = ""
    config = {"recursion_limit": 100}
    for output in app.stream(initial_state, config=config, stream_mode="updates"):
        for node, data in output.items():
            if data is not None and "messages" in data:
                last_msg = data["messages"][-1]
                if isinstance(last_msg, AIMessage) and last_msg.content:
                    final_message = last_msg.content
            if data is not None and "error" in data and data["error"] and data["error"] != "DONE":
                return f"Error: {data['error']}"
    
    return final_message

if __name__ == "__main__":
    print("--- Git Committer Agent ---")
    result = run_commiter()
    print(f"\nGenerated Commit Message:\n{result}")
