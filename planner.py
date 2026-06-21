import os
import re
from typing import Optional
from dotenv import load_dotenv
from langchain_core.messages import SystemMessage, HumanMessage
from state import Plan, AgentState

def is_valid_key(key: Optional[str]) -> bool:
    """Checks if the key is configured and not just a placeholder."""
    if not key:
        return False
    key_clean = key.strip("'\" ")
    if not key_clean:
        return False
    # Detect typical template placeholders
    placeholders = ["your_", "_key_here", "placeholder", "api_key_here"]
    for p in placeholders:
        if p in key_clean.lower():
            return False
    return True

def get_llm():
    """
    Retrieves the LLM based on configured environment variables.
    Checks GEMINI_API_KEY (or GOOGLE_API_KEY) first, then falls back to OPENAI_API_KEY, and then GROQ_API_KEY.
    Cleans out placeholder values to prevent underlying SDK libraries from picking them up.
    """
    load_dotenv()
    
    # Remove placeholders from os.environ
    for env_var in ["GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "GROQ_API_KEY", "OLLAMA_MODEL"]:
        val = os.environ.get(env_var)
        if val and not is_valid_key(val):
            os.environ.pop(env_var, None)
            
    ollama_model = os.environ.get("OLLAMA_MODEL")
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    groq_key = os.environ.get("GROQ_API_KEY")
    
    if ollama_model:
        from langchain_openai import ChatOpenAI
        base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        return ChatOpenAI(
            base_url=base_url,
            api_key="ollama",  # Ollama doesn't validate API keys, but we pass this to satisfy the OpenAI client.
            model=ollama_model,
            temperature=0.0
        )
    elif gemini_key:
        from langchain_google_genai import ChatGoogleGenerativeAI
        if "GOOGLE_API_KEY" not in os.environ:
            os.environ["GOOGLE_API_KEY"] = gemini_key
        return ChatGoogleGenerativeAI(
            model="gemini-1.5-flash",
            temperature=0.0
        )
    elif openai_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.0
        )
    elif groq_key:
        from langchain_groq import ChatGroq
        return ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.0
        )
    else:
        raise ValueError(
            "No valid LLM API keys or Ollama models found! Please configure OLLAMA_MODEL, GEMINI_API_KEY, OPENAI_API_KEY, or GROQ_API_KEY in your .env file."
        )

def get_step_context(goal: str, step: dict) -> str:
    """
    Finds the segment of the user goal that is most relevant to the given step.
    If no specific segment stands out, defaults to the full lowercase goal.
    """
    goal_lower = goal.lower()
    # Split by common sentence / clause delimiters
    parts = re.split(r'[.;!\n]|\band\s+then\b|\bthen\b|\band\b', goal, flags=re.IGNORECASE)
    parts = [p.strip() for p in parts if p.strip()]
    
    if not parts:
        return goal_lower
        
    action = step.get("action", "")
    parameters = step.get("parameters", {})
    
    best_part = goal_lower
    best_score = -1
    
    # Clues from step parameters
    paths_to_check = []
    if "path" in parameters:
        paths_to_check.append(parameters["path"])
    if "new_path" in parameters:
        paths_to_check.append(parameters["new_path"])
        
    path_keywords = []
    for p in paths_to_check:
        base = os.path.basename(p)
        if base:
            path_keywords.append(base.lower())
            name_no_ext, ext = os.path.splitext(base)
            if name_no_ext and name_no_ext != base:
                path_keywords.append(name_no_ext.lower())
            if ext:
                path_keywords.append(ext.lower())
                
    command = parameters.get("command", "")
    command_keywords = []
    if command:
        for word in re.split(r'[\s/\\:]', command):
            word_clean = word.strip(".'\"()[]{}")
            if word_clean:
                command_keywords.append(word_clean.lower())
                
    url = parameters.get("url", "")
    query = parameters.get("query", "")
    other_keywords = []
    if url:
        other_keywords.append(url.lower())
        from urllib.parse import urlparse
        domain = urlparse(url).netloc
        if domain:
            other_keywords.append(domain.lower())
    if query:
        other_keywords.extend(query.lower().split())

    for part in parts:
        part_lower = part.lower()
        score = 0
        
        # Check path matches
        for kw in path_keywords:
            if kw in part_lower:
                score += 10
                
        # Check command matches
        for kw in command_keywords:
            if kw in part_lower:
                score += 5
                
        # Check URL/query matches
        for kw in other_keywords:
            if kw in part_lower:
                score += 5
                
        # Check action verb matches
        if action in ["create_folder", "create_file"]:
            if "create" in part_lower or "make" in part_lower or "write" in part_lower or "new" in part_lower:
                score += 2
        elif action in ["delete_folder", "delete_file"]:
            if "delete" in part_lower or "remove" in part_lower or "destroy" in part_lower or "clean" in part_lower:
                score += 2
        elif action == "rename_folder":
            if "rename" in part_lower or "move" in part_lower:
                score += 2
        elif action == "read_file":
            if "read" in part_lower or "get" in part_lower or "show" in part_lower or "print" in part_lower:
                score += 2
        elif action == "write_file":
            if "write" in part_lower or "save" in part_lower or "add" in part_lower:
                score += 2
        elif action == "open_url":
            if "open" in part_lower or "go" in part_lower or "visit" in part_lower:
                score += 2
        elif action == "search_google":
            if "search" in part_lower or "google" in part_lower or "find" in part_lower:
                score += 2
        elif action == "extract_text":
            if "extract" in part_lower or "text" in part_lower or "get" in part_lower:
                score += 2
        elif action == "run_command":
            if "run" in part_lower or "execute" in part_lower or "command" in part_lower or "python" in part_lower or "bash" in part_lower or "sh" in part_lower:
                score += 2

        if score > best_score:
            best_score = score
            best_part = part_lower
            
    if best_score > 0:
        return best_part
    return goal_lower

def validate_plan_steps(goal: str, steps: list) -> tuple[bool, str]:
    """
    Validates semantic correctness of planned steps before running them.
    Ensures correct action mapping and relative folder/path resolution.
    """
    goal_lower = goal.lower()
    
    file_keywords = ["file", "document", ".txt", ".py", ".md", "read", "write", "content"]
    folder_keywords = ["folder", "directory"]
    
    valid_actions = {
        "create_folder", "delete_folder", "rename_folder",
        "create_file", "delete_file", "read_file", "write_file",
        "open_url", "search_google", "extract_text", "run_command",
        "get_ui_tree", "get_focused_element", "click_element", "type_text",
        "find_element", "press_key", "open_app", "close_app", "activate_app"
    }
    
    for idx, step in enumerate(steps):
        action = step.get("action")
        tool = step.get("tool")
        parameters = step.get("parameters", {})
        
        # 1. Enforce Action Catalog constraints
        if action not in valid_actions:
            return False, f"Step {idx+1}: Action '{action}' is not in the supported catalog."
            
        # 2. Tool-action alignment check
        if action in ["search_google", "extract_text"]:
            if tool != "browser":
                return False, f"Step {idx+1}: Browser action '{action}' must use 'browser' tool (got '{tool}')."
        elif action == "open_url":
            if tool not in ["browser", "mac"]:
                return False, f"Step {idx+1}: Action 'open_url' must use 'browser' or 'mac' tool (got '{tool}')."
        elif action == "run_command":
            if tool != "terminal":
                return False, f"Step {idx+1}: Terminal action '{action}' must use 'terminal' tool (got '{tool}')."
        elif action in ["get_ui_tree", "get_focused_element", "click_element", "type_text", "find_element", "press_key", "open_app", "close_app", "activate_app"]:
            if tool != "mac":
                return False, f"Step {idx+1}: macOS action '{action}' must use 'mac' tool (got '{tool}')."
        else:
            if tool != "file":
                return False, f"Step {idx+1}: File action '{action}' must use 'file' tool (got '{tool}')."
            
        # Extract context for the specific step
        step_context = get_step_context(goal, step)
        
        has_file_indicator = any(kw in step_context for kw in file_keywords)
        has_folder_indicator = any(kw in step_context for kw in folder_keywords)

        # 3. Semantic Action Selection Rules
        if "delete" in step_context:
            if "file" in step_context and action == "delete_folder":
                return False, f"Step {idx+1}: Goal request is 'delete file' but 'delete_folder' action was selected. Use 'delete_file'."
            if "folder" in step_context and action == "delete_file":
                return False, f"Step {idx+1}: Goal request is 'delete folder' but 'delete_file' action was selected. Use 'delete_folder'."

        if "create" in step_context or "make" in step_context:
            if "file" in step_context and action == "create_folder":
                return False, f"Step {idx+1}: Goal request is 'create file' but 'create_folder' action was selected. Use 'create_file'."
            if "folder" in step_context and action == "create_file":
                return False, f"Step {idx+1}: Goal request is 'create folder' but 'create_file' action was selected. Use 'create_folder'."
                
        # 4. Keyword indicator safety checks
        if has_file_indicator and not has_folder_indicator:
            if action in ["delete_folder", "create_folder"] and "folder" not in step_context:
                return False, f"Step {idx+1}: Selected folder action '{action}' for a file-centric request. Use file actions (e.g. 'delete_file' or 'create_file')."
                
        if has_folder_indicator and not has_file_indicator:
            if action in ["create_file", "delete_file", "read_file", "write_file"] and "file" not in step_context:
                return False, f"Step {idx+1}: Selected file action '{action}' for a folder-centric request. Use folder actions (e.g. 'delete_folder' or 'create_folder')."

        # 5. Path Resolution checks ("under projects", "inside projects", "in projects")
        if tool == "file":
            path = parameters.get("path", "")
            if any(term in goal_lower for term in ["projects folder", "inside projects", "in projects", "under projects"]):
                if not path.startswith("projects/"):
                    return False, f"Step {idx+1}: Target path '{path}' does not resolve nested 'projects/' directory. Use 'projects/{path}'."
                
    return True, ""

def planner_node(state: AgentState) -> dict:
    """
    Planner Node: Takes the user's natural language goal and converts it
    into a structured plan containing sequential steps of filesystem and browser actions.
    Employs an internal self-correction loop checking semantics and paths.
    """
    goal = state.get("goal", "")
    from state import print_debug_info
    
    try:
        llm = get_llm()
        structured_llm = llm.with_structured_output(Plan)
        
        system_prompt = (
            "You are a precise filesystem, browser, and terminal planner AI agent.\n"
            "Your objective is to translate a user request into a step-by-step sequential plan, OR determine if the request is conversational and requires no tools.\n\n"
            "REQUEST TYPES:\n"
            "1. 'NO_TOOL': Use this request type for conversational requests, greetings, small talk, thank yous, or questions asking about your capabilities or who you are (e.g. 'hi', 'hello', 'hey', 'thanks', 'thank you', 'what can you do', 'who are you'). For 'NO_TOOL' requests, leave the steps list empty.\n"
            "2. 'TOOL': Use this request type for any request requiring active tasks using filesystem, browser, or terminal execution tools. For 'TOOL' requests, you must provide a list of steps to achieve the goal.\n\n"
            "EXPLICIT ACTION CATALOG:\n"
            "1. Tool: 'file' (Filesystem operations)\n"
            "   Folders (use only when user specifies a folder or directory):\n"
            "   - 'create_folder': Create a directory. Parameters: {'path': <str>}\n"
            "   - 'delete_folder': Delete a directory. Parameters: {'path': <str>}\n"
            "   - 'rename_folder': Rename a directory. Parameters: {'path': <str>, 'new_path': <str>}\n"
            "   Files (use when user specifies a file, document, file extensions (.txt, .py, .md), or asks to read/write file content):\n"
            "   - 'create_file': Create empty file or with content. Parameters: {'path': <str>, 'content': <str> (optional)}\n"
            "   - 'delete_file': Delete a file. Parameters: {'path': <str>}\n"
            "   - 'read_file': Read file content. Parameters: {'path': <str>}\n"
            "   - 'write_file': Write content to file. Parameters: {'path': <str>, 'content': <str>}\n\n"
            "2. Tool: 'browser' (Playwright web browser operations)\n"
            "   - 'search_google': Execute a query search on Google. Parameters: {'query': <str>}\n"
            "   - 'extract_text': Extract inner text content of body locator. Parameters: {} (empty dict)\n"
            "   - 'open_url': Navigate Playwright browser. Parameters: {'url': <str>}\n\n"
            "3. Tool: 'terminal' (Terminal / shell command execution)\n"
            "   - 'run_command': Execute a single shell command in the terminal. Parameters: {'command': <str>}\n\n"
            "4. Tool: 'mac' (macOS system control and accessibility operations)\n"
            "   - 'get_ui_tree': Inspect focused application and return its simplified accessibility tree. Parameters: {} (empty dict)\n"
            "   - 'get_focused_element': Return information about the currently focused UI element. Parameters: {} (empty dict)\n"
            "   - 'click_element': Click a UI element matching the identifier. Parameters: {'identifier': <str>}\n"
            "   - 'type_text': Type text into the currently focused text field. Parameters: {'text': <str>}\n"
            "   - 'find_element': Search the current accessibility tree for UI elements matching a query. Parameters: {'query': <str>}\n"
            "   - 'press_key': Send keyboard actions (e.g. Enter, Return, Tab, Escape, Space, ArrowUp, ArrowDown, ArrowLeft, ArrowRight, Cmd+L, Cmd+T, Cmd+W, Cmd+R, Cmd+C, Cmd+V, Cmd+A). Parameters: {'key': <str>}\n"
            "   - 'open_app': Open / launch a macOS application. Parameters: {'app_name': <str>}\n"
            "   - 'close_app': Close / quit a macOS application. Parameters: {'app_name': <str>}\n"
            "   - 'activate_app': Activate / bring a macOS application to the foreground. Parameters: {'app_name': <str>}\n"
            "   - 'open_url': Open a URL in the browser. Parameters: {'url': <str>}\n\n"
            "PLANNING RULES:\n"
            "1. You must carefully distinguish between folders and files. Only use folder actions if 'folder' or 'directory' is explicitly requested.\n"
            "2. Improve Path Resolution: Correctly resolve relative nesting. If the user requests a file operation 'under projects folder', 'inside projects', or 'in projects', prepend the parent path: e.g. 'projects/testing'.\n"
            "3. Enforce Correct Tool: Browser actions ('search_google', 'extract_text') MUST use the 'browser' tool. File actions must use the 'file' tool. Terminal actions ('run_command') MUST use the 'terminal' tool. All macOS, UI, keypress, URL launch, application control and accessibility actions ('get_ui_tree', 'get_focused_element', 'click_element', 'type_text', 'find_element', 'press_key', 'open_app', 'close_app', 'activate_app', 'open_url') MUST use the 'mac' tool (except when 'open_url' is used with Playwright browser logic like 'extract_text', in which case it uses the 'browser' tool).\n"
            "4. Minimize Steps & Redundancy:\n"
            "   - Use the minimum number of steps required to achieve the goal.\n"
            "   - Avoid redundant actions. Every action must directly contribute to the goal.\n"
            "   - Prefer direct website access (`open_url`) over Google search (`search_google`) when an official website is obvious (e.g., for LangGraph, go directly to langgraph.co).\n"
            "   - If information has already been extracted, do not perform unnecessary searches or URL navigations.\n"
            "5. Safety constraint for Accessibility actions: Only generate 'click_element' or 'type_text' if the user explicitly requested that specific action in their request. Never autonomously generate clicks or text inputs for exploratory loops.\n"
            "6. Search before click rule: Always generate a 'find_element' step before generating a 'click_element' step to first locate the UI element.\n\n"
            "FEW-SHOT EXAMPLES:\n"
            "Example 1:\n"
            "Request: hi\n"
            "Plan: {'request_type': 'NO_TOOL', 'steps': []}\n\n"
            "Example 2:\n"
            "Request: What can you do?\n"
            "Plan: {'request_type': 'NO_TOOL', 'steps': []}\n\n"
            "Example 3:\n"
            "Request: create a folder named TestFolder\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'file', 'action': 'create_folder', 'parameters': {'path': 'TestFolder'}}]}\n\n"
            "Example 4:\n"
            "Request: Open github.com\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'open_url', 'parameters': {'url': 'https://github.com'}}]}\n\n"
            "Example 5:\n"
            "Request: Run hello.py\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'terminal', 'action': 'run_command', 'parameters': {'command': 'python hello.py'}}]}\n\n"
            "Example 6:\n"
            "Request: What UI element is focused?\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'get_focused_element', 'parameters': {}}]}\n\n"
            "Example 7:\n"
            "Request: Click the Search button\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'find_element', 'parameters': {'query': 'Search'}}, {'tool': 'mac', 'action': 'click_element', 'parameters': {'identifier': 'Search'}}]}\n\n"
            "Example 8:\n"
            "Request: Type hello world\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'type_text', 'parameters': {'text': 'hello world'}}]}\n\n"
            "Example 9:\n"
            "Request: Press Enter\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'press_key', 'parameters': {'key': 'Enter'}}]}\n\n"
            "Example 10:\n"
            "Request: Open a new browser tab\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'press_key', 'parameters': {'key': 'Cmd+T'}}]}\n\n"
            "Example 11:\n"
            "Request: Find the address bar\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'find_element', 'parameters': {'query': 'address bar'}}]}\n\n"
            "Example 12:\n"
            "Request: Open Safari\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'open_app', 'parameters': {'app_name': 'Safari'}}]}\n\n"
            "Example 13:\n"
            "Request: Switch to VS Code\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'activate_app', 'parameters': {'app_name': 'Visual Studio Code'}}]}\n\n"
            "Example 14:\n"
            "Request: Close Calculator\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'close_app', 'parameters': {'app_name': 'Calculator'}}]}\n\n"
            "Example 15:\n"
            "Request: Open openai.com\n"
            "Plan: {'request_type': 'TOOL', 'steps': [{'tool': 'mac', 'action': 'open_url', 'parameters': {'url': 'https://openai.com'}}]}\n"
        )
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Request: {goal}")
        ]
        
        max_retries = 3
        last_error = ""
        
        for attempt in range(max_retries):
            plan_result = structured_llm.invoke(messages)
            
            request_type = plan_result.request_type if hasattr(plan_result, "request_type") else "TOOL"
            
            # Parse Pydantic results
            steps = []
            for s in plan_result.steps:
                steps.append({
                    "tool": s.tool,
                    "action": s.action.value if hasattr(s.action, "value") else str(s.action),
                    "parameters": s.parameters
                })
                
            if request_type == "NO_TOOL":
                res = {
                    "plan": [],
                    "request_type": "NO_TOOL",
                    "current_step": 0,
                    "status": "SUCCESS",
                    "errors": [],
                    "executed_steps": [],
                    "retry_count": 0,
                    "max_retries": 1,
                    "recovery_reason": "",
                    "validation_error": None
                }
                print_debug_info("planner", {**state, **res})
                return res
                
            if not steps:
                raise ValueError("LLM generated an empty plan for a TOOL request.")
                
            # Perform validation check
            is_valid, validation_error = validate_plan_steps(goal, steps)
            if is_valid:
                res = {
                    "plan": steps,
                    "request_type": "TOOL",
                    "current_step": 0,
                    "status": "RUNNING",
                    "errors": [],
                    "executed_steps": [],
                    "retry_count": 0,
                    "max_retries": 1,
                    "recovery_reason": "",
                    "validation_error": None
                }
                print_debug_info("planner", {**state, **res})
                return res
                
            # Self-correction: append feedback message and loop
            last_error = validation_error
            messages.append(HumanMessage(
                content=(
                    f"Attempt {attempt+1} generated an invalid plan: {validation_error}\n"
                    f"Please review the rules carefully and regenerate a correct plan."
                )
            ))
            
        res = {
            "plan": [],
            "request_type": "TOOL",
            "current_step": 0,
            "status": "FAILED",
            "errors": [f"Planner validation failed after {max_retries} attempts. Last error: {last_error}"],
            "executed_steps": [],
            "retry_count": 0,
            "max_retries": 1,
            "recovery_reason": "",
            "validation_error": None
        }
        print_debug_info("planner", {**state, **res})
        return res
        
    except Exception as e:
        res = {
            "plan": [],
            "request_type": "TOOL",
            "current_step": 0,
            "status": "FAILED",
            "errors": [f"Planner Error: {str(e)}"],
            "executed_steps": [],
            "retry_count": 0,
            "max_retries": 1,
            "recovery_reason": "",
            "validation_error": None
        }
        print_debug_info("planner", {**state, **res})
        return res

