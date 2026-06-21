import json
from pydantic import BaseModel, Field
from state import AgentState
from planner import get_llm
from langchain_core.messages import SystemMessage, HumanMessage

class GoalStatus(BaseModel):
    goal_achieved: bool = Field(
        description="True if the user's goal has been fully completed successfully, False otherwise."
    )
    explanation: str = Field(
        description="Explanation of why the goal is complete or what is still missing."
    )

def goal_checker_node(state: AgentState) -> dict:
    """
    Goal Checker Node: Evaluates observations and action history to determine if the goal is fully achieved.
    Also appends the last executed step and validation results to action_history.
    """
    goal = state.get("goal", "")
    observations = state.get("observations", [])
    action_history = list(state.get("action_history", []))
    executed_steps = state.get("executed_steps", [])
    iteration_count = state.get("iteration_count", 0)
    max_iterations = state.get("max_iterations", 10)
    
    # 1. Update action history trace with validation error details if any
    if executed_steps:
        last_exec = executed_steps[-1]
        result = last_exec.get("result", {})
        val_err = state.get("validation_error")
        if val_err and not val_err.get("success"):
            # Map validation error as result failure to inform reasoner
            result = {**result, "success": False, "error": val_err.get("message")}
            
        action_history.append({
            "iteration": iteration_count,
            "action": last_exec.get("step"),
            "result": result
        })

    # 2. Invoke LLM to verify if the goal has been accomplished
    try:
        llm = get_llm()
        structured_llm = llm.with_structured_output(GoalStatus)
        
        system_prompt = (
            "You are a goal verification agent.\n"
            "Analyze the user's goal, the history of actions executed, and the current state observation (focused application, tree, elements) to determine if the goal has been successfully and fully achieved.\n"
            "Provide a boolean decision (goal_achieved = True/False) along with a brief explanation."
        )
        
        current_obs = observations[-1] if observations else {}
        active_app = current_obs.get("active_app", "Unknown")
        focused_element = current_obs.get("focused_element")
        ui_tree_text = current_obs.get("ui_tree_text", "No UI Tree text available.")
        
        history_lines = []
        for item in action_history:
            it = item.get("iteration", 0)
            action_dict = item.get("action", {})
            result_dict = item.get("result", {})
            act_str = f"{action_dict.get('tool')}:{action_dict.get('action')}({action_dict.get('parameters', {})})"
            res_str = "Success" if result_dict.get("success") else f"Failed: {result_dict.get('error') or result_dict.get('message')}"
            history_lines.append(f"Iteration {it}: Action: {act_str} -> {res_str}")
        history_str = "\n".join(history_lines)
        
        human_content = (
            f"Goal: {goal}\n\n"
            f"Action History Executed:\n{history_str or 'No actions executed yet.'}\n\n"
            f"Current Active Application: {active_app}\n"
            f"Focused Element: {json.dumps(focused_element) if focused_element else 'None'}\n\n"
            f"Current Application UI Tree:\n{ui_tree_text}\n"
        )
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_content)
        ]
        
        status_res = structured_llm.invoke(messages)
        goal_achieved = status_res.goal_achieved
        explanation = status_res.explanation
        
    except Exception as e:
        goal_achieved = False
        explanation = f"Error running goal checker: {str(e)}"

    # 3. Determine loop state progression & response updates
    res = {
        "action_history": action_history,
        "goal_status": explanation
    }

    if goal_achieved:
        res["status"] = "SUCCESS"
        state_artifacts = list(state.get("artifacts", []))
        state_artifacts.append({
            "type": "text",
            "source": "computer_use_agent",
            "content": f"The computer control agent successfully completed the goal. Goal checker verification: {explanation}"
        })
        res["artifacts"] = state_artifacts
    elif iteration_count >= max_iterations:
        res["status"] = "FAILED"
        res["errors"] = list(state.get("errors", [])) + [f"Failsafe limit of {max_iterations} iterations exceeded. Last status: {explanation}"]
    else:
        res["status"] = "RUNNING"

    from state import print_debug_info
    print_debug_info("goal_checker", {**state, **res})
    return res
