import time
from AppKit import NSWorkspace
from tools.mac_tool import MacTool
from state import AgentState

def observer_node(state: AgentState) -> dict:
    """
    Observer Node: Gathers environment state (active app, focused element, UI tree)
    and stores it in the state's observations history.
    """
    # 1. Initialize state parameters if not yet present
    observations = state.get("observations")
    if observations is None:
        observations = []
        
    action_history = state.get("action_history")
    if action_history is None:
        action_history = []
        
    iteration_count = state.get("iteration_count")
    if iteration_count is None:
        iteration_count = 0
        
    max_iterations = state.get("max_iterations")
    if max_iterations is None:
        max_iterations = 10
        
    current_context = state.get("current_context")
    if current_context is None:
        current_context = {}

    # 2. Increment iteration count
    iteration_count += 1

    # 3. Retrieve frontmost active application details
    try:
        workspace = NSWorkspace.sharedWorkspace()
        frontmost_app = workspace.frontmostApplication()
        active_app = frontmost_app.localizedName() if frontmost_app else "Unknown"
    except Exception:
        active_app = "Unknown"

    # 4. Query accessibility tree structure and focused details
    try:
        mac_tool = MacTool()
        ui_tree_res = mac_tool.get_ui_tree()
        focused_element_res = mac_tool.get_focused_element()
        
        ui_tree = ui_tree_res.get("tree") if ui_tree_res.get("success") else None
        ui_tree_text = ui_tree_res.get("tree_text") if ui_tree_res.get("success") else "Failed to retrieve tree: " + str(ui_tree_res.get("error", "Unknown error"))
        focused_element = focused_element_res.get("element") if focused_element_res.get("success") else None
    except Exception as e:
        ui_tree = None
        ui_tree_text = f"Error retrieving UI tree: {str(e)}"
        focused_element = None

    # 5. Append current observation payload
    observation = {
        "active_app": active_app,
        "focused_element": focused_element,
        "ui_tree": ui_tree,
        "ui_tree_text": ui_tree_text,
        "timestamp": float(time.time())
    }
    observations.append(observation)

    # 6. Update Agent State fields
    res = {
        "observations": observations,
        "action_history": action_history,
        "iteration_count": iteration_count,
        "max_iterations": max_iterations,
        "current_context": current_context
    }
    
    # Render updated state for logs
    from state import print_debug_info
    print_debug_info("observer", {**state, **res})
    return res
