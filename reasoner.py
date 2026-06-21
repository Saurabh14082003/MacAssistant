import json
from pydantic import BaseModel, Field
from state import AgentState, ActionType
from planner import get_llm
from langchain_core.messages import SystemMessage, HumanMessage

class SingleAction(BaseModel):
    tool: str = Field(
        description="The tool to use. Must be 'mac' for macOS system control."
    )
    action: ActionType = Field(
        description="The tool action to execute."
    )
    parameters: dict = Field(
        description="Parameters required for the action. Must map to the exact action schema requirements."
    )
    reasoning: str = Field(
        description="Explanation of why this action was chosen."
    )

def reasoner_node(state: AgentState) -> dict:
    """
    Reasoner Node: Review history and current observations to select exactly
    ONE next action to execute.
    """
    goal = state.get("goal", "")
    observations = state.get("observations", [])
    action_history = state.get("action_history", [])
    
    # 1. Format action history context
    history_lines = []
    for item in action_history:
        it = item.get("iteration", 0)
        action_dict = item.get("action", {})
        result_dict = item.get("result", {})
        
        act_str = f"{action_dict.get('tool')}:{action_dict.get('action')}({action_dict.get('parameters', {})})"
        res_str = "Success" if result_dict.get("success") else f"Failed: {result_dict.get('error') or result_dict.get('message')}"
        history_lines.append(f"Iteration {it}: Action: {act_str} -> {res_str}")
    history_str = "\n".join(history_lines)

    # 2. Extract current state context from latest observation
    current_obs = observations[-1] if observations else {}
    active_app = current_obs.get("active_app", "Unknown")
    focused_element = current_obs.get("focused_element")
    ui_tree_text = current_obs.get("ui_tree_text", "No UI Tree text available.")

    # 3. Construct prompt
    human_content = (
        f"Goal: {goal}\n\n"
        f"Action History:\n{history_str or 'No actions executed yet.'}\n\n"
        f"Current Active Application: {active_app}\n"
        f"Focused Element: {json.dumps(focused_element) if focused_element else 'None'}\n\n"
        f"Current Application UI Tree:\n{ui_tree_text}\n"
    )

    try:
        llm = get_llm()
        structured_llm = llm.with_structured_output(SingleAction)
        
        system_prompt = (
            "You are a precise macOS computer control agent operating in an Observe ➔ Reason ➔ Act loop.\n"
            "Your task is to select the EXACTLY ONE NEXT ACTION to execute to achieve the user's goal.\n\n"
            "CRITICAL INSTRUCTIONS:\n"
            "1. Output ONLY ONE action. Do NOT plan multiple steps or generate a sequence of actions.\n"
            "2. Base your reasoning on actual observations. Do not assume UI elements are present unless they are visible in the UI Tree or Focused Element.\n"
            "3. If an action fails or does not achieve the expected result, try a different strategy, find the element again, or adjust parameters.\n"
            "4. Search before click rule: Always perform 'find_element' first to locate a UI element before executing a 'click_element' or 'type_text' action on it. This makes interactions reliable.\n\n"
            "EXPLICIT ACTIONS SCHEMA:\n"
            "- open_app: Launch a macOS application. Parameters: {'app_name': <str>}\n"
            "- close_app: Close a macOS application. Parameters: {'app_name': <str>}\n"
            "- activate_app: Switch focus to a macOS application. Parameters: {'app_name': <str>}\n"
            "- open_url: Open URL in default browser or frontmost browser. Parameters: {'url': <str>}\n"
            "- find_element: Search UI elements in active window. Parameters: {'query': <str>}\n"
            "- click_element: Click element identified by search path/ID. Parameters: {'identifier': <str>}\n"
            "- type_text: Type text into currently focused text field. Parameters: {'text': <str>}\n"
            "- press_key: Send keyboard action (e.g. 'Enter', 'Escape', 'Cmd+T'). Parameters: {'key': <str>}\n"
            "- get_ui_tree: Retrieve current UI tree. Parameters: {}\n"
            "- get_focused_element: Check focused element. Parameters: {}\n\n"
            "Set tool to 'mac' for all macOS actions."
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_content)
        ]
        
        chosen_action = structured_llm.invoke(messages)
        
        tool = chosen_action.tool
        action = chosen_action.action.value if hasattr(chosen_action.action, "value") else str(chosen_action.action)
        parameters = chosen_action.parameters
        
    except Exception as e:
        # Fallback to get_ui_tree to prevent crashing
        tool = "mac"
        action = "get_ui_tree"
        parameters = {}

    step = {
        "tool": tool,
        "action": action,
        "parameters": parameters
    }
    
    res = {
        "plan": [step],
        "current_step": 0,
        "status": "RUNNING"
    }
    
    from state import print_debug_info
    print_debug_info("reasoner", {**state, **res})
    return res
