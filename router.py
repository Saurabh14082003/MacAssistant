from pydantic import BaseModel, Field
from state import AgentState
from planner import get_llm
from langchain_core.messages import SystemMessage, HumanMessage

class RouteDecision(BaseModel):
    mode: str = Field(
        description="The execution mode to use. Must be 'WORKFLOW' or 'COMPUTER_USE'."
    )
    request_type: str = Field(
        description="The request type. Must be 'NO_TOOL' for purely conversational or capability questions, 'TOOL' if tools are required to achieve the goal."
    )
    reasoning: str = Field(
        description="Brief explanation of why this mode was chosen."
    )

def router_node(state: AgentState) -> dict:
    """
    Router Node: Inspects the goal to decide if it maps to WORKFLOW or COMPUTER_USE mode,
    or is conversational (NO_TOOL).
    """
    goal = state.get("goal", "")
    
    try:
        llm = get_llm()
        structured_llm = llm.with_structured_output(RouteDecision)
        
        system_prompt = (
            "You are an intelligent routing agent for an assistant with two execution modes:\n\n"
            "1. WORKFLOW MODE (mode='WORKFLOW'):\n"
            "   Use this mode for file operations, terminal/shell commands, and Playwright browser text extraction.\n"
            "   Examples:\n"
            "   - 'Create a file named hello.py'\n"
            "   - 'Run script verify_mac_tool.py'\n"
            "   - 'Create a folder projects'\n"
            "   - 'Search Google for Python tutorial and extract text'\n\n"
            "2. COMPUTER_USE MODE (mode='COMPUTER_USE'):\n"
            "   Use this mode for active UI control and accessibility actions like opening Safari, searching/clicking buttons, key presses, navigating desktop applications, and UI interactions.\n"
            "   Examples:\n"
            "   - 'Open Safari and search LangGraph'\n"
            "   - 'Click Login button'\n"
            "   - 'Navigate application UIs'\n"
            "   - 'Interact with desktop applications'\n"
            "   - 'Open Safari'\n"
            "   - 'Open TextEdit and type Hello'\n\n"
            "For purely conversational requests (e.g., greetings like 'hi', 'hello', small talk, thank yous, or questions about capabilities like 'What can you do?'), select request_type='NO_TOOL' and mode='WORKFLOW'. Otherwise, select request_type='TOOL'."
        )
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Goal: {goal}")
        ]
        
        decision = structured_llm.invoke(messages)
        mode = decision.mode
        request_type = decision.request_type
        
    except Exception as e:
        # Heuristic fallback if LLM routing fails
        goal_lower = goal.lower()
        request_type = "TOOL"
        if any(greet in goal_lower for greet in ["hi", "hello", "hey", "thanks", "thank you", "what can you do", "who are you"]):
            request_type = "NO_TOOL"
            mode = "WORKFLOW"
        elif any(keyword in goal_lower for keyword in ["safari", "click", "type", "press", "textedit", "chrome", "app", "ui", "button"]):
            mode = "COMPUTER_USE"
        else:
            mode = "WORKFLOW"
            
    res = {
        "mode": mode,
        "request_type": request_type
    }
    
    from state import print_debug_info
    print_debug_info("router", {**state, **res})
    return res
