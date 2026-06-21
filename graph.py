from langgraph.graph import StateGraph, START, END
from state import AgentState
from router import router_node
from planner import planner_node
from executor import executor_node
from validator import validator_node
from response_generator import response_generator_node
from recovery import recovery_node
from observer import observer_node
from reasoner import reasoner_node
from goal_checker import goal_checker_node

def route_after_router(state: AgentState) -> str:
    """
    Conditional routing edge after the router node.
    Routes conversational requests and general workflows to the planner,
    and active OS control to the observer node.
    """
    if state.get("request_type") == "NO_TOOL":
        return "planner"
    elif state.get("mode") == "COMPUTER_USE":
        return "observer"
    else:
        return "planner"

def route_after_planner(state: AgentState) -> str:
    """
    Conditional routing edge after the planner node execution.
    If the planner fails to generate a plan, terminate the workflow.
    If the request requires no tools, route directly to response generator.
    Otherwise, move to execution.
    """
    if state.get("status") == "FAILED":
        return END
    if state.get("request_type") == "NO_TOOL":
        return "response_generator"
    return "executor"

def route_after_validator(state: AgentState) -> str:
    """
    Conditional routing edge after validation.
    If mode is COMPUTER_USE, proceed directly to the goal checker.
    Otherwise, handle workflow routing (success -> response, failed -> recovery, running -> executor).
    """
    if state.get("mode") == "COMPUTER_USE":
        return "goal_checker"

    status = state.get("status")
    if status == "SUCCESS":
        return "response_generator"
    elif status == "FAILED":
        return "recovery"
    elif status == "RUNNING":
        return "executor"
    else:
        return "recovery"

def route_after_recovery(state: AgentState) -> str:
    """
    Conditional routing edge after the recovery node.
    If recovery node decides to retry (status == 'RUNNING'), go back to executor.
    Otherwise (status == 'SUCCESS' or 'FAILED'), route to the response generator.
    """
    status = state.get("status")
    if status == "RUNNING":
        return "executor"
    else:
        return "response_generator"

def route_after_goal_checker(state: AgentState) -> str:
    """
    Conditional routing edge after the goal checker.
    If the goal checker determined the goal is achieved (status == SUCCESS) or max
    iterations are reached (status == FAILED), route to the response generator.
    Otherwise, repeat the loop by routing to the observer.
    """
    status = state.get("status")
    if status in ["SUCCESS", "FAILED"]:
        return "response_generator"
    return "observer"

def create_agent_graph():
    """
    Creates and compiles the LangGraph state workflow.
    """
    # Create the graph state
    workflow = StateGraph(AgentState)
    
    # Define nodes
    workflow.add_node("router", router_node)
    workflow.add_node("planner", planner_node)
    workflow.add_node("executor", executor_node)
    workflow.add_node("validator", validator_node)
    workflow.add_node("recovery", recovery_node)
    workflow.add_node("response_generator", response_generator_node)
    workflow.add_node("observer", observer_node)
    workflow.add_node("reasoner", reasoner_node)
    workflow.add_node("goal_checker", goal_checker_node)
    
    # Set the starting node
    workflow.add_edge(START, "router")
    
    # Add conditional routing from the router node
    workflow.add_conditional_edges(
        "router",
        route_after_router,
        {
            "planner": "planner",
            "observer": "observer"
        }
    )

    # Add conditional routing from the planner node
    workflow.add_conditional_edges(
        "planner",
        route_after_planner,
        {
            END: END,
            "executor": "executor",
            "response_generator": "response_generator"
        }
    )

    # Executor node leads directly to Validator node for validation
    workflow.add_edge("executor", "validator")
    
    # Add conditional routing from the validator node
    workflow.add_conditional_edges(
        "validator",
        route_after_validator,
        {
            "goal_checker": "goal_checker",
            "response_generator": "response_generator",
            "recovery": "recovery",
            "executor": "executor"
        }
    )
    
    # Add conditional routing from the recovery node
    workflow.add_conditional_edges(
        "recovery",
        route_after_recovery,
        {
            "executor": "executor",
            "response_generator": "response_generator"
        }
    )
    
    # Connect computer-use path nodes
    workflow.add_edge("observer", "reasoner")
    workflow.add_edge("reasoner", "executor")
    
    # Add conditional routing from the goal checker node
    workflow.add_conditional_edges(
        "goal_checker",
        route_after_goal_checker,
        {
            "response_generator": "response_generator",
            "observer": "observer"
        }
    )
    
    # Connect response_generator to the end
    workflow.add_edge("response_generator", END)
    
    # Compile workflow
    return workflow.compile()

