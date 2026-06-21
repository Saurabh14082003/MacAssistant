import os
from state import AgentState
from state import print_debug_info

def recovery_node(state: AgentState) -> dict:
    """
    Recovery Node: Analyzes the failed step validation and execution results,
    decides whether to retry the step, skip it (goal considered achieved),
    or fail the workflow.
    """
    plan = state.get("plan", [])
    current_step_idx = state.get("current_step", 0)
    validation_error = state.get("validation_error")
    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 1)
    recovery_reason = state.get("recovery_reason", "")
    errors = list(state.get("errors", []))
    
    if current_step_idx < 0 or current_step_idx >= len(plan):
        res = {
            "status": "FAILED",
            "errors": errors + ["Recovery Error: current_step out of range."]
        }
        print_debug_info("recovery", {**state, **res})
        return res
        
    step = plan[current_step_idx]
    action = step.get("action")
    
    error_type = "VALIDATION_FAILED"
    error_message = "Unknown error"
    if validation_error:
        error_type = validation_error.get("error_type", "VALIDATION_FAILED")
        error_message = validation_error.get("message", "Unknown error")
        
    recovery_possible = False
    new_reason = ""
    
    # 1. Evaluate recovery options based on error type and action
    if action == "delete_file" and error_type == "FILE_NOT_FOUND":
        recovery_possible = True
        new_reason = "The file did not exist, so no deletion was required."
    elif action == "delete_folder" and error_type == "FOLDER_NOT_FOUND":
        recovery_possible = True
        new_reason = "The folder did not exist, so no deletion was required."
    elif action == "create_folder" and error_type == "FOLDER_ALREADY_EXISTS":
        recovery_possible = True
        new_reason = "The folder already existed, so creation was skipped."
    elif action == "create_file" and error_type == "FILE_ALREADY_EXISTS":
        recovery_possible = True
        new_reason = "The file already existed, so creation was skipped."
        
    # 2. Apply Recovery Policy
    if recovery_possible:
        # Step considered achieved/skipped. Advance to next step or finish.
        next_step_idx = current_step_idx + 1
        
        # Combine recovery reasons
        combined_reason = recovery_reason
        if combined_reason:
            combined_reason += " " + new_reason
        else:
            combined_reason = new_reason
            
        if next_step_idx >= len(plan):
            res = {
                "status": "SUCCESS",
                "current_step": next_step_idx,
                "recovery_reason": combined_reason,
                "retry_count": 0,
                "validation_error": None
            }
        else:
            res = {
                "status": "RUNNING",
                "current_step": next_step_idx,
                "recovery_reason": combined_reason,
                "retry_count": 0,
                "validation_error": None
            }
    else:
        # Check for retry policy (COMMAND_FAILED, EMPTY_CONTENT, ACCESSIBILITY_ERROR, APPLESCRIPT_ERROR, MAC_ERROR)
        can_retry = (error_type in ["COMMAND_FAILED", "EMPTY_CONTENT", "ACCESSIBILITY_ERROR", "APPLESCRIPT_ERROR", "MAC_ERROR"])
        
        if can_retry and retry_count < max_retries:
            # Increment retry count, clear validation error, and loop back to executor
            new_retry_count = retry_count + 1
            
            res = {
                "status": "RUNNING",
                "retry_count": new_retry_count,
                "validation_error": None
            }
        else:
            # Maximum retries exceeded or recovery not possible. Terminate workflow.
            res = {
                "status": "FAILED",
                "errors": errors + [f"Step {current_step_idx+1} ({action}) failed validation and cannot be recovered. Error: {error_message}"]
            }
            
    print_debug_info("recovery", {**state, **res})
    return res
