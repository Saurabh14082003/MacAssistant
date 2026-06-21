from state import AgentState
from tools.file_tool import FileTool

def executor_node(state: AgentState) -> dict:
    """
    Executor Node: Fetches the plan step corresponding to current_step,
    runs the FileTool, and logs the execution result.
    """
    plan = state.get("plan", [])
    current_step_idx = state.get("current_step", 0)
    executed_steps = list(state.get("executed_steps", []))
    errors = list(state.get("errors", []))
    
    # Boundary check
    if current_step_idx < 0 or current_step_idx >= len(plan):
        err_msg = f"Executor index error: step index {current_step_idx} out of range [0, {len(plan)-1}]."
        res = {
            "status": "FAILED",
            "errors": errors + [err_msg]
        }
        from state import print_debug_info
        print_debug_info("executor", {**state, **res})
        return res
        
    step = plan[current_step_idx]
    tool_name = step.get("tool", "file")
    action = step.get("action")
    parameters = step.get("parameters", {})
    
    # Execute the operation using FileTool
    file_tool = FileTool(base_dir=".")
    
    if tool_name == "file":
        result = file_tool.execute(action, parameters)
    elif tool_name == "browser":
        from tools.browser_tool import BrowserTool
        browser_tool = BrowserTool()
        if action == "open_url":
            result = browser_tool.open_url(parameters.get("url", ""))
        elif action == "search_google":
            result = browser_tool.search_google(parameters.get("query", ""))
        elif action == "extract_text":
            result = browser_tool.extract_text()
        else:
            result = {"success": False, "error": f"Unsupported browser action '{action}'."}
    elif tool_name == "terminal":
        from tools.terminal_tool import TerminalTool
        terminal_tool = TerminalTool()
        if action == "run_command":
            result = terminal_tool.run_command(parameters.get("command", ""))
        else:
            result = {"success": False, "error": f"Unsupported terminal action '{action}'."}
    elif tool_name == "mac":
        from tools.mac_tool import MacTool
        mac_tool = MacTool()
        result = mac_tool.execute(action, parameters)
    elif tool_name == "accessibility":
        from tools.accessibility_tool import AccessibilityTool
        accessibility_tool = AccessibilityTool()
        if action == "get_ui_tree":
            result = accessibility_tool.get_ui_tree()
        elif action == "get_focused_element":
            result = accessibility_tool.get_focused_element()
        elif action == "click_element":
            result = accessibility_tool.click_element(parameters.get("identifier", ""))
        elif action == "type_text":
            result = accessibility_tool.type_text(parameters.get("text", ""))
        elif action == "find_element":
            result = accessibility_tool.find_element(parameters.get("query", ""))
        elif action == "press_key":
            result = accessibility_tool.press_key(parameters.get("key", ""))
        else:
            result = {"success": False, "error": f"Unsupported accessibility action '{action}'."}
    elif tool_name == "applescript":
        from tools.applescript_tool import AppleScriptTool
        applescript_tool = AppleScriptTool()
        result = applescript_tool.execute(action, parameters)
    else:
        result = {"success": False, "error": f"Unsupported tool '{tool_name}' requested."}
        
    # Record the execution outcome
    executed_steps.append({
        "step_index": current_step_idx,
        "step": step,
        "result": result
    })
    
    # Retrieve current artifacts
    artifacts = list(state.get("artifacts", []))
    
    # Extract artifacts if execution succeeded (or for terminal commands)
    if result.get("success", False) or tool_name == "terminal":
        if tool_name == "file" and action == "read_file":
            artifacts.append({
                "type": "file_read",
                "source": parameters.get("path", ""),
                "content": result.get("content", "")
            })
        elif tool_name == "browser" and action == "extract_text":
            source_url = "browser"
            try:
                from tools.browser_tool import BrowserTool
                bt = BrowserTool()
                if bt.page:
                    source_url = bt.page.url
            except Exception:
                pass
                
            artifacts.append({
                "type": "text",
                "source": source_url,
                "content": result.get("text", "")
            })
        elif tool_name == "terminal" and action == "run_command":
            artifacts.append({
                "type": "terminal_output",
                "command": parameters.get("command", ""),
                "stdout": result.get("stdout", ""),
                "stderr": result.get("stderr", ""),
                "exit_code": result.get("exit_code", -1)
            })
        elif tool_name == "mac":
            if action == "get_focused_element":
                artifacts.append({
                    "type": "focused_element",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "content": result.get("element"),
                    "result": result
                })
            elif action == "get_ui_tree":
                artifacts.append({
                    "type": "ui_tree",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "content": result.get("tree"),
                    "tree_text": result.get("tree_text"),
                    "result": result
                })
            elif action == "click_element":
                artifacts.append({
                    "type": "clicked_element",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "identifier": parameters.get("identifier", ""),
                    "clicked_element_details": result.get("clicked_element_details"),
                    "result": result
                })
            elif action == "type_text":
                artifacts.append({
                    "type": "typed_text",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "text": parameters.get("text", ""),
                    "before_value": result.get("before_value", ""),
                    "after_value": result.get("after_value", ""),
                    "result": result
                })
            elif action == "find_element":
                artifacts.append({
                    "type": "element_match",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "query": parameters.get("query", ""),
                    "found": result.get("found", False),
                    "role": result.get("role", ""),
                    "title": result.get("title", ""),
                    "description": result.get("description", ""),
                    "identifier": result.get("identifier", ""),
                    "path": result.get("path", ""),
                    "confidence": result.get("confidence", 0.0),
                    "matches": result.get("matches", []),
                    "result": result
                })
            elif action == "press_key":
                artifacts.append({
                    "type": "key_press",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "key": parameters.get("key", ""),
                    "result": result
                })
            elif action in ["open_app", "activate_app", "close_app"]:
                art_type = "app_opened" if action == "open_app" else ("app_activated" if action == "activate_app" else "app_closed")
                artifacts.append({
                    "type": art_type,
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "app": parameters.get("app_name", ""),
                    "script": result.get("script", ""),
                    "result": result
                })
            elif action == "open_url":
                artifacts.append({
                    "type": "url_opened",
                    "source": "mac",
                    "action": action,
                    "strategy": result.get("strategy"),
                    "url": parameters.get("url", ""),
                    "script": result.get("script", ""),
                    "result": result
                })
        elif tool_name == "accessibility":
            if action == "get_focused_element":
                artifacts.append({
                    "type": "focused_element",
                    "source": "accessibility",
                    "content": result.get("element")
                })
            elif action == "get_ui_tree":
                artifacts.append({
                    "type": "ui_tree",
                    "source": "accessibility",
                    "content": result.get("tree"),
                    "tree_text": result.get("tree_text")
                })
            elif action == "click_element":
                artifacts.append({
                    "type": "clicked_element",
                    "source": "accessibility",
                    "identifier": parameters.get("identifier", ""),
                    "clicked_element_details": result.get("clicked_element_details")
                })
            elif action == "type_text":
                artifacts.append({
                    "type": "typed_text",
                    "source": "accessibility",
                    "text": parameters.get("text", ""),
                    "before_value": result.get("before_value", ""),
                    "after_value": result.get("after_value", "")
                })
            elif action == "find_element":
                artifacts.append({
                    "type": "element_match",
                    "source": "accessibility",
                    "query": parameters.get("query", ""),
                    "found": result.get("found", False),
                    "role": result.get("role", ""),
                    "title": result.get("title", ""),
                    "description": result.get("description", ""),
                    "identifier": result.get("identifier", ""),
                    "path": result.get("path", ""),
                    "confidence": result.get("confidence", 0.0),
                    "matches": result.get("matches", [])
                })
            elif action == "press_key":
                artifacts.append({
                    "type": "key_press",
                    "source": "accessibility",
                    "key": parameters.get("key", "")
                })
        elif tool_name == "applescript":
            if action in ["open_app", "activate_app", "close_app"]:
                art_type = "app_opened" if action == "open_app" else ("app_activated" if action == "activate_app" else "app_closed")
                artifacts.append({
                    "type": art_type,
                    "source": "applescript",
                    "app": parameters.get("app_name", ""),
                    "script": result.get("script", ""),
                    "result": result
                })
            elif action == "open_url":
                artifacts.append({
                    "type": "url_opened",
                    "source": "applescript",
                    "url": parameters.get("url", ""),
                    "script": result.get("script", ""),
                    "result": result
                })
            
    res = {
        "executed_steps": executed_steps,
        "artifacts": artifacts
    }
    from state import print_debug_info
    print_debug_info("executor", {**state, **res})
    return res
