import os
from state import AgentState

def map_error_to_type(action: str, err_msg: str) -> str:
    err_msg_lower = err_msg.lower()
    if action == "delete_file" and ("not exist" in err_msg_lower or "no such file" in err_msg_lower or "not found" in err_msg_lower):
        return "FILE_NOT_FOUND"
    elif action == "delete_folder" and ("not exist" in err_msg_lower or "no such" in err_msg_lower or "not found" in err_msg_lower):
        return "FOLDER_NOT_FOUND"
    elif action == "create_file" and ("already exists" in err_msg_lower or "file exists" in err_msg_lower):
        return "FILE_ALREADY_EXISTS"
    elif action == "create_folder" and ("already exists" in err_msg_lower or "file exists" in err_msg_lower):
        return "FOLDER_ALREADY_EXISTS"
    elif action == "run_command":
        return "COMMAND_FAILED"
    elif action == "extract_text" and ("empty" in err_msg_lower or not err_msg_lower.strip()):
        return "EMPTY_CONTENT"
    elif action in ["get_focused_element", "get_ui_tree", "click_element", "type_text", "find_element", "press_key", "open_app", "close_app", "activate_app", "open_url"]:
        if "accessibility" in err_msg_lower or "trusted" in err_msg_lower:
            return "ACCESSIBILITY_ERROR"
        elif "applescript" in err_msg_lower or "osascript" in err_msg_lower:
            return "APPLESCRIPT_ERROR"
        return "MAC_ERROR"
    
    if "file not found" in err_msg_lower or "no such file" in err_msg_lower:
        return "FILE_NOT_FOUND"
    if "folder not found" in err_msg_lower or "directory not found" in err_msg_lower:
        return "FOLDER_NOT_FOUND"
    if "already exists" in err_msg_lower:
        if "file" in err_msg_lower:
            return "FILE_ALREADY_EXISTS"
        if "folder" in err_msg_lower or "directory" in err_msg_lower:
            return "FOLDER_ALREADY_EXISTS"
            
    return "VALIDATION_FAILED"


def validator_node(state: AgentState) -> dict:
    """
    Validator Node: Audits the filesystem to confirm that the changes 
    made by the executor actually succeeded and are correct.
    """
    executed_steps = state.get("executed_steps", [])
    errors = list(state.get("errors", []))
    plan = state.get("plan", [])
    current_step_idx = state.get("current_step", 0)
    recovery_reason = state.get("recovery_reason", "")
    
    if not executed_steps:
        res = {
            "status": "FAILED",
            "errors": errors + ["Validator Error: No steps have been executed yet."]
        }
        from state import print_debug_info
        print_debug_info("validator", {**state, **res})
        return res
        
    last_execution = executed_steps[-1]
    step = last_execution["step"]
    result = last_execution["result"]
    action = step.get("action")
    parameters = step.get("parameters", {})
    
    # Resolve paths relative to current working directory safely
    def get_abs_path(p: str) -> str:
        return os.path.abspath(p)
        
    def refresh_workspace():
        try:
            from Foundation import NSRunLoop, NSDate
            NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.1))
        except Exception:
            pass
        
    # 1. If execution itself reports failure, validation fails immediately
    if not result.get("success", False) and action != "run_command":
        err = result.get("error", "Execution failed without details.")
        res = {
            "status": "FAILED",
            "errors": errors + [f"Validation failed (execution failed): {err}"],
            "validation_error": {
                "success": False,
                "error_type": map_error_to_type(action, err),
                "message": f"Execution failed: {err}"
            }
        }
        from state import print_debug_info
        print_debug_info("validator", {**state, **res})
        return res
        
    validation_passed = True
    validation_error = ""
    
    try:
        if action == "create_folder":
            path = parameters.get("path")
            abs_path = get_abs_path(path)
            execution_msg = result.get("message", "")
            if "already exists" in execution_msg:
                validation_passed = False
                validation_error = f"Folder '{path}' already exists."
            elif not os.path.exists(abs_path):
                validation_passed = False
                validation_error = f"Folder '{path}' does not exist after creation."
            elif not os.path.isdir(abs_path):
                validation_passed = False
                validation_error = f"Path '{path}' exists but is not a folder."
                
        elif action == "delete_folder":
            path = parameters.get("path")
            abs_path = get_abs_path(path)
            if os.path.exists(abs_path):
                validation_passed = False
                validation_error = f"Folder '{path}' still exists after deletion."
                
        elif action == "delete_file":
            path = parameters.get("path")
            abs_path = get_abs_path(path)
            if os.path.exists(abs_path):
                validation_passed = False
                validation_error = f"File '{path}' still exists after deletion."
                
        elif action == "rename_folder":
            path = parameters.get("path")
            new_path = parameters.get("new_path")
            abs_src = get_abs_path(path)
            abs_dst = get_abs_path(new_path)
            if os.path.exists(abs_src):
                validation_passed = False
                validation_error = f"Source path '{path}' still exists after renaming."
            if not os.path.exists(abs_dst):
                validation_passed = False
                validation_error = f"Destination path '{new_path}' was not found after renaming."
                
        elif action == "create_file":
            path = parameters.get("path")
            content = parameters.get("content", "")
            abs_path = get_abs_path(path)
            if not os.path.exists(abs_path):
                validation_passed = False
                validation_error = f"File '{path}' does not exist after creation."
            elif not os.path.isfile(abs_path):
                validation_passed = False
                validation_error = f"Path '{path}' exists but is not a file."
            elif content:
                with open(abs_path, "r", encoding="utf-8") as f:
                    file_content = f.read()
                if file_content != content:
                    validation_passed = False
                    validation_error = f"File '{path}' contents mismatch. Expected: '{content}', Got: '{file_content}'"
                    
        elif action == "read_file":
            path = parameters.get("path")
            abs_path = get_abs_path(path)
            if not os.path.exists(abs_path):
                validation_passed = False
                validation_error = f"File '{path}' does not exist for reading."
            elif "content" not in result:
                validation_passed = False
                validation_error = f"Read operation did not return file contents in result."
                
        elif action == "write_file":
            path = parameters.get("path")
            content = parameters.get("content", "")
            abs_path = get_abs_path(path)
            if not os.path.exists(abs_path):
                validation_passed = False
                validation_error = f"File '{path}' does not exist after write."
            else:
                with open(abs_path, "r", encoding="utf-8") as f:
                    file_content = f.read()
                if file_content != content:
                    validation_passed = False
                    validation_error = f"File '{path}' contents mismatch after write. Expected: '{content}', Got: '{file_content}'"
        elif action == "open_url" and step.get("tool") == "browser":
            expected_url = parameters.get("url", "")
            actual_url = result.get("url", "")
            def clean_url(u):
                return u.lower().replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")
            if clean_url(expected_url) not in clean_url(actual_url):
                validation_passed = False
                validation_error = f"Expected URL to contain '{expected_url}', but got '{actual_url}'."
        elif action == "search_google":
            query = parameters.get("query", "")
            actual_url = result.get("url", "")
            if "google.com/search" not in actual_url.lower():
                validation_passed = False
                validation_error = f"Browser is not on Google search results page. Current URL: '{actual_url}'."
            else:
                import urllib.parse
                query_slug = urllib.parse.quote_plus(query.lower())
                query_plain = query.lower().replace(" ", "+")
                if query_slug not in actual_url.lower() and query_plain not in actual_url.lower():
                    validation_passed = False
                    validation_error = f"Search query '{query}' was not found in the search results URL: '{actual_url}'."
        elif action == "extract_text":
            extracted_text = result.get("text", "")
            if not extracted_text or not extracted_text.strip():
                validation_passed = False
                validation_error = "Extracted text is empty."
        elif action == "run_command":
            exit_code = result.get("exit_code", -1)
            if exit_code != 0:
                validation_passed = False
                err_msg = result.get("stderr") or result.get("error") or "No error output provided."
                validation_error = f"Command failed with exit code {exit_code}. Error: {err_msg}"
        elif action == "get_focused_element":
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to get focused element.")
            elif not result.get("element"):
                validation_passed = False
                validation_error = "No focused element data returned."
        elif action == "get_ui_tree":
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to get UI tree.")
            elif not result.get("tree"):
                validation_passed = False
                validation_error = "No UI tree data returned."
        elif action == "click_element":
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to click element.")
        elif action == "type_text":
            expected_text = parameters.get("text", "")
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to type text.")
            elif result.get("after_value", "") != expected_text:
                validation_passed = False
                validation_error = f"Expected text field value to be '{expected_text}', but got '{result.get('after_value')}'."
        elif action == "find_element":
            query = parameters.get("query", "")
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to find element.")
            elif not result.get("found", False):
                validation_passed = False
                validation_error = f"No elements matching '{query}' were found."
            else:
                matches = result.get("matches", [])
                if len(matches) > 1:
                    disambig_msg = f"Disambiguation: Multiple matches found for query '{query}'. Chose highest confidence match: '{result.get('title') or result.get('role')}' (confidence {result.get('confidence')})."
                    if recovery_reason:
                        recovery_reason += " " + disambig_msg
                    else:
                        recovery_reason = disambig_msg
        elif action == "press_key":
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to send keyboard event.")
        elif action == "open_app":
            app_name = parameters.get("app_name", "")
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to run AppleScript to open app.")
            else:
                refresh_workspace()
                from AppKit import NSWorkspace
                running_apps = NSWorkspace.sharedWorkspace().runningApplications()
                is_running = any(app.localizedName().lower() == app_name.lower() for app in running_apps)
                if not is_running:
                    validation_passed = False
                    validation_error = f"Application '{app_name}' is not running after open_app."
        elif action == "activate_app":
            app_name = parameters.get("app_name", "")
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to run AppleScript to activate app.")
            else:
                refresh_workspace()
                from AppKit import NSWorkspace
                frontmost_app = NSWorkspace.sharedWorkspace().frontmostApplication()
                if not frontmost_app or frontmost_app.localizedName().lower() != app_name.lower():
                    validation_passed = False
                    validation_error = f"Application '{app_name}' is not active/frontmost. Frontmost app is '{frontmost_app.localizedName() if frontmost_app else 'None'}'."
        elif action == "close_app":
            app_name = parameters.get("app_name", "")
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to run AppleScript to close app.")
            else:
                import time
                time.sleep(0.5)
                refresh_workspace()
                from AppKit import NSWorkspace
                running_apps = NSWorkspace.sharedWorkspace().runningApplications()
                is_running = any(app.localizedName().lower() == app_name.lower() for app in running_apps)
                if is_running:
                    validation_passed = False
                    validation_error = f"Application '{app_name}' is still running after close_app."
        elif action == "open_url" and step.get("tool") == "mac":
            if not result.get("success", False):
                validation_passed = False
                validation_error = result.get("error", "Failed to run AppleScript to open URL.")
            else:
                refresh_workspace()
                from AppKit import NSWorkspace
                running_apps = NSWorkspace.sharedWorkspace().runningApplications()
                browsers = ["safari", "google chrome", "firefox", "arc", "opera", "microsoft edge"]
                has_browser_running = any(app.localizedName().lower() in browsers for app in running_apps)
                if not has_browser_running:
                    validation_passed = False
                    validation_error = "No browser application is running after open_url."
        else:
            validation_passed = False
            validation_error = f"Unknown action type: '{action}'."

            
    except Exception as e:
        validation_passed = False
        validation_error = f"Validation exception during '{action}': {str(e)}"
        
    if not validation_passed:
        res = {
            "status": "FAILED",
            "errors": errors + [validation_error],
            "validation_error": {
                "success": False,
                "error_type": map_error_to_type(action, validation_error),
                "message": validation_error
            }
        }
        from state import print_debug_info
        print_debug_info("validator", {**state, **res})
        return res
        
    # Check if there are remaining steps in the plan
    recovery_reason = state.get("recovery_reason", "")
    retry_count = state.get("retry_count", 0)
    if retry_count > 0:
        if action == "run_command":
            reason = "The command initially failed but succeeded after retry."
        elif action == "extract_text":
            reason = "Browser extraction returned empty content but succeeded after retry."
        else:
            reason = f"Step {current_step_idx+1} initially failed but succeeded after retry."
        
        if recovery_reason:
            recovery_reason += " " + reason
        else:
            recovery_reason = reason

    if current_step_idx >= len(plan) - 1:
        # Entire plan validated successfully!
        res = {
            "status": "SUCCESS",
            "recovery_reason": recovery_reason,
            "validation_error": None
        }
        from state import print_debug_info
        print_debug_info("validator", {**state, **res})
        return res
    else:
        # Move to the next step
        res = {
            "current_step": current_step_idx + 1,
            "status": "RUNNING",
            "recovery_reason": recovery_reason,
            "retry_count": 0,
            "validation_error": None
        }
        from state import print_debug_info
        print_debug_info("validator", {**state, **res})
        return res
