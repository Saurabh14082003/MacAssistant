from langchain_core.messages import SystemMessage, HumanMessage
from state import AgentState
import planner

def response_generator_node(state: AgentState) -> dict:
    """
    Response Generator Node: Synthesizes a final response for the user
    based on the original goal and the collected artifacts.
    """
    goal = state.get("goal", "")
    artifacts = state.get("artifacts", [])
    request_type = state.get("request_type", "TOOL")
    from state import print_debug_info
    
    if request_type == "TOOL" and not artifacts and not state.get("recovery_reason"):
        res = {
            "final_response": "I apologize, but I was unable to collect any relevant information to answer your request."
        }
        print_debug_info("response_generator", {**state, **res})
        return res
        
    try:
        llm = planner.get_llm()
        
        if request_type == "NO_TOOL":
            system_prompt = (
                "You are a helpful, polite, and concise AI assistant.\n"
                "The user's query is a simple greeting, thank you, or conversational request that did not require tool usage.\n"
                "Respond naturally and politely. Keep it brief and directly helpful."
            )
            human_content = f"User Request: {goal}\nPlease respond:"
        else:
            # Compile artifacts to string representation for LLM prompt
            artifacts_str = ""
            for idx, art in enumerate(artifacts):
                art_type = art.get("type", "unknown")
                source = art.get("source", "unknown")
                if art_type == "terminal_output":
                    source = "terminal"
                    content = (
                        f"Command: {art.get('command', '')}\n"
                        f"Exit Code: {art.get('exit_code', '')}\n"
                        f"Stdout: {art.get('stdout', '')}\n"
                        f"Stderr: {art.get('stderr', '')}"
                    )
                else:
                    content = art.get("content", "")
                artifacts_str += f"--- Artifact {idx+1} ({art_type}) ---\nSource: {source}\nContent:\n{content}\n\n"
                
            system_prompt = (
                "You are a helpful, concise assistant reporting the results of an executed workflow.\n"
                "The user's goal has already been fully executed and completed. The plan has already finished.\n"
                "Your job is to report the final outcomes/results of the completed actions, NOT to give step-by-step instructions or tutor the user on how to do it.\n\n"
                "CRITICAL RULES:\n"
                "1. Never explain how to perform completed actions.\n"
                "2. Never return step-by-step instructions for successful executions.\n"
                "3. Report outcomes and results directly. Be direct, clear, and concise.\n"
                "4. Use the provided artifacts as your primary source of truth.\n"
                "5. Do not invent or assume any facts that are not present in the artifacts.\n"
                "6. If recovery occurred (as described in Recovery Info), you must naturally incorporate it into your final response (e.g. explain that a folder already existed and creation was skipped, or a file did not exist and deletion was skipped, or that a command failed initially but succeeded after retry).\n\n"
                "EXAMPLES:\n"
                "----------------------------------\n"
                "Goal: Run hello.py\n"
                "Artifacts:\n"
                "--- Artifact 1 (terminal_output) ---\n"
                "Source: terminal\n"
                "Content:\n"
                "Command: python hello.py\n"
                "Exit Code: 0\n"
                "Stdout: Hello\n"
                "Stderr:\n\n"
                "Response:\n"
                "The script executed successfully.\n\n"
                "Output:\n"
                "Hello\n"
                "----------------------------------\n"
                "Goal: Show Python version\n"
                "Artifacts:\n"
                "--- Artifact 1 (terminal_output) ---\n"
                "Source: terminal\n"
                "Content:\n"
                "Command: python --version\n"
                "Exit Code: 0\n"
                "Stdout: Python 3.13.2\n"
                "Stderr:\n\n"
                "Response:\n"
                "Python version: 3.13.2\n"
                "----------------------------------\n"
                "Goal: Tell me about Python\n"
                "Artifacts:\n"
                "--- Artifact 1 (text) ---\n"
                "Source: www.python.org\n"
                "Content:\n"
                "Python is a high-level programming language known for readability and versatility.\n\n"
                "Response:\n"
                "Python is a high-level, readable, and versatile programming language.\n"
                "----------------------------------\n"
                "Goal: Delete file notes.txt\n"
                "Artifacts:\n"
                "[None]\n\n"
                "Response:\n"
                "File notes.txt was deleted successfully.\n"
                "----------------------------------"
            )
            
            recovery_reason = state.get("recovery_reason", "")
            recovery_str = f"Recovery Info:\n{recovery_reason}\n\n" if recovery_reason else ""
            
            human_content = (
                f"User Goal: {goal}\n\n"
                f"{recovery_str}"
                f"Collected Artifacts:\n"
                f"{artifacts_str}\n"
                f"Please synthesize the final response:"
            )
            
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_content)
        ]
        
        response = llm.invoke(messages)
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        res = {
            "final_response": response_text
        }
        print_debug_info("response_generator", {**state, **res})
        return res
    except Exception as e:
        res = {
            "final_response": f"Failed to generate a final response due to an error: {str(e)}"
        }
        print_debug_info("response_generator", {**state, **res})
        return res
