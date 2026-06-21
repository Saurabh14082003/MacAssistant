from enum import Enum
from typing import TypedDict, List, Dict, Any, Optional
from pydantic import BaseModel, Field
import os

class ActionType(str, Enum):
    CREATE_FOLDER = "create_folder"
    DELETE_FOLDER = "delete_folder"
    RENAME_FOLDER = "rename_folder"
    CREATE_FILE = "create_file"
    DELETE_FILE = "delete_file"
    READ_FILE = "read_file"
    WRITE_FILE = "write_file"
    OPEN_URL = "open_url"
    SEARCH_GOOGLE = "search_google"
    EXTRACT_TEXT = "extract_text"
    RUN_COMMAND = "run_command"
    GET_UI_TREE = "get_ui_tree"
    GET_FOCUSED_ELEMENT = "get_focused_element"
    CLICK_ELEMENT = "click_element"
    TYPE_TEXT = "type_text"
    FIND_ELEMENT = "find_element"
    PRESS_KEY = "press_key"
    OPEN_APP = "open_app"
    CLOSE_APP = "close_app"
    ACTIVATE_APP = "activate_app"

class PlanStep(BaseModel):
    tool: str = Field(
        description="The tool to use. Can be 'file', 'browser', 'terminal', or 'mac'."
    )
    action: ActionType = Field(
        description="The tool action to execute."
    )
    parameters: Dict[str, Any] = Field(
        description=(
            "Parameters required for the action:\n"
            "- 'create_folder': requires 'path' (str)\n"
            "- 'delete_folder': requires 'path' (str)\n"
            "- 'rename_folder': requires 'path' (str) and 'new_path' (str)\n"
            "- 'create_file': requires 'path' (str), and optional 'content' (str)\n"
            "- 'delete_file': requires 'path' (str)\n"
            "- 'read_file': requires 'path' (str)\n"
            "- 'write_file': requires 'path' (str) and 'content' (str)\n"
            "- 'open_url': requires 'url' (str)\n"
            "- 'search_google': requires 'query' (str)\n"
            "- 'extract_text': requires no parameters (empty dict {})\n"
            "- 'run_command': requires 'command' (str)\n"
            "- 'get_ui_tree': requires no parameters (empty dict {})\n"
            "- 'get_focused_element': requires no parameters (empty dict {})\n"
            "- 'click_element': requires 'identifier' (str)\n"
            "- 'type_text': requires 'text' (str)\n"
            "- 'find_element': requires 'query' (str)\n"
            "- 'press_key': requires 'key' (str)\n"
            "- 'open_app': requires 'app_name' (str)\n"
            "- 'close_app': requires 'app_name' (str)\n"
            "- 'activate_app': requires 'app_name' (str)"
        )
    )

class Plan(BaseModel):
    request_type: str = Field(
        default="TOOL",
        description="The type of the request. Set to 'NO_TOOL' for conversational messages (greetings, thanks, questions about capabilities) that do not require any tools. Set to 'TOOL' if tools (file, browser, terminal) are needed to complete the user request."
    )
    steps: List[PlanStep] = Field(
        default=[],
        description="A list of sequential plan steps to achieve the user's goal. For 'NO_TOOL' requests, this must be an empty list."
    )

class AgentState(TypedDict):
    goal: str
    plan: List[Dict[str, Any]]
    request_type: str  # "TOOL" or "NO_TOOL"
    current_step: int
    executed_steps: List[Dict[str, Any]]
    errors: List[str]
    status: str  # "RUNNING", "SUCCESS", "FAILED"
    artifacts: List[Dict[str, Any]]
    final_response: str
    retry_count: int
    max_retries: int
    recovery_reason: str
    validation_error: Optional[Dict[str, Any]]
    # Computer-Use Fields
    mode: Optional[str]
    observations: Optional[List[Dict[str, Any]]]
    current_context: Optional[Dict[str, Any]]
    goal_status: Optional[str]
    action_history: Optional[List[Dict[str, Any]]]
    iteration_count: Optional[int]
    max_iterations: Optional[int]

def print_debug_info(node_name: str, state: dict) -> None:
    """
    Prints detailed execution state using Rich if DEBUG_MODE is active in the environment
    or in the state.
    """
    debug_env = os.environ.get("DEBUG_MODE", "false").lower() in ("true", "1")
    debug_state = state.get("debug_mode", False)
    if not (debug_env or debug_state):
        return

    try:
        from rich.console import Console
        from rich.panel import Panel
        from rich.table import Table
        from rich.syntax import Syntax
        import json

        console = Console()

        console.print()
        console.print(f"[bold magenta]=== DEBUG INFO ({node_name.upper()} NODE) ===[/bold magenta]")

        # 1. Goal
        console.print(f"[bold cyan]Goal:[/bold cyan] {state.get('goal', 'N/A')}")

        # 2. Generated Plan
        plan = state.get("plan", [])
        if plan:
            plan_table = Table(title="Generated Plan", border_style="cyan", show_header=True)
            plan_table.add_column("Step", justify="center")
            plan_table.add_column("Tool")
            plan_table.add_column("Action")
            plan_table.add_column("Parameters")
            for i, step in enumerate(plan):
                plan_table.add_row(
                    str(i + 1),
                    step.get("tool", "N/A"),
                    step.get("action", "N/A"),
                    json.dumps(step.get("parameters", {}))
                )
            console.print(plan_table)
        else:
            console.print("[bold yellow]Generated Plan:[/bold yellow] None / Empty")

        # 3. Current State
        state_copy = {k: v for k, v in state.items() if k not in ["debug_mode"]}
        state_json = json.dumps(state_copy, indent=2, default=str)
        console.print(Panel(Syntax(state_json, "json", theme="monokai"), title="Current State", border_style="magenta"))

        # 4. Artifacts
        artifacts = state.get("artifacts", [])
        if artifacts:
            console.print(Panel(Syntax(json.dumps(artifacts, indent=2, default=str), "json", theme="monokai"), title="Artifacts", border_style="green"))
        else:
            console.print("[bold green]Artifacts:[/bold green] None")

        # 5. Executed Steps
        executed = state.get("executed_steps", [])
        if executed:
            exec_table = Table(title="Executed Steps", border_style="yellow", show_header=True)
            exec_table.add_column("Idx", justify="center")
            exec_table.add_column("Step Details")
            exec_table.add_column("Result Success")
            exec_table.add_column("Result Details")
            for item in executed:
                step_val = item.get("step", {})
                res_val = item.get("result", {})
                exec_table.add_row(
                    str(item.get("step_index", "N/A")),
                    f"{step_val.get('tool')}:{step_val.get('action')}",
                    "[green]Yes[/green]" if res_val.get("success", False) else "[red]No[/red]",
                    json.dumps({k: v for k, v in res_val.items() if k != "success"}, default=str)
                )
            console.print(exec_table)
        else:
            console.print("[bold yellow]Executed Steps:[/bold yellow] None")

        # 6. Errors
        errors = state.get("errors", [])
        if errors:
            console.print(Panel("\n".join(errors), title="Errors", border_style="red"))
        else:
            console.print("[bold red]Errors:[/bold red] None")

        # 6.5. Recovery Info
        if any(state.get(k) is not None and state.get(k) != "" for k in ["retry_count", "recovery_reason", "validation_error"]):
            recovery_table = Table(title="Recovery Status", border_style="magenta", show_header=True)
            recovery_table.add_column("Field")
            recovery_table.add_column("Value")
            
            val_err = state.get("validation_error")
            err_type = val_err.get("error_type", "None") if val_err else "None"
            
            recovery_table.add_row("Error Type", str(err_type))
            recovery_table.add_row("Recovery Reason", str(state.get("recovery_reason", "")))
            recovery_table.add_row("Retry Count", f"{state.get('retry_count', 0)} / {state.get('max_retries', 1)}")
            recovery_table.add_row("Status", str(state.get("status", "N/A")))
            console.print(recovery_table)

        # 6.6 Accessibility Debug Info (when applicable)
        accessibility_artifacts = [a for a in artifacts if a.get("source") == "accessibility"]
        if accessibility_artifacts:
            acc_table = Table(title="Accessibility API Interactions", border_style="magenta", show_header=True)
            acc_table.add_column("Type", style="bold cyan")
            acc_table.add_column("Details", style="white")
            
            for art in accessibility_artifacts:
                art_type = art.get("type")
                if art_type == "focused_element":
                    content = art.get("content") or {}
                    details = f"App: [bold yellow]{content.get('app_name', 'N/A')}[/bold yellow], Role: {content.get('role', 'N/A')}, Title: '{content.get('title', 'N/A')}', Value: '{content.get('value', 'N/A')}'"
                    acc_table.add_row("Focused Element", details)
                elif art_type == "ui_tree":
                    tree_text = art.get("tree_text") or ""
                    summary = "\n".join(tree_text.splitlines()[:10])
                    if len(tree_text.splitlines()) > 10:
                        summary += "\n... (truncated)"
                    acc_table.add_row("UI Tree (Summary)", summary)
                elif art_type == "clicked_element":
                    details = f"Target: '{art.get('identifier')}', Clicked: {art.get('clicked_element_details', {}).get('role')} (Title: '{art.get('clicked_element_details', {}).get('title')}')"
                    acc_table.add_row("Clicked Element", details)
                elif art_type == "typed_text":
                    details = f"Text: '{art.get('text')}', Before Value: '{art.get('before_value')}', After Value: '{art.get('after_value')}'"
                    acc_table.add_row("Typed Text", details)
                elif art_type == "element_match":
                    found_str = "[green]Found[/green]" if art.get("found") else "[red]Not Found[/red]"
                    details = f"Query: '{art.get('query')}' ({found_str})\n"
                    if art.get("found"):
                        details += f"Role: [bold yellow]{art.get('role')}[/bold yellow], Title: '{art.get('title')}', Confidence: [green]{art.get('confidence')}[/green]\n"
                        details += f"Path: {art.get('path')}"
                        matches = art.get("matches", [])
                        if len(matches) > 1:
                            details += f"\nOther Matches ({len(matches)} total):"
                            for m in matches[:3]:
                                details += f"\n  - {m.get('role')} '{m.get('title')}': confidence {m.get('confidence')}"
                            if len(matches) > 3:
                                details += f"\n  - ... ({len(matches) - 3} more)"
                    acc_table.add_row("Element Search", details)
                elif art_type == "key_press":
                    details = f"Key Pressed Sent: [bold yellow]{art.get('key')}[/bold yellow]"
                    acc_table.add_row("Key Press", details)
            console.print(acc_table)

        # 6.7 AppleScript Debug Info (when applicable)
        applescript_artifacts = [a for a in artifacts if a.get("source") == "applescript"]
        if applescript_artifacts:
            as_table = Table(title="AppleScript Executions", border_style="blue", show_header=True)
            as_table.add_column("Type", style="bold cyan")
            as_table.add_column("Details", style="white")
            
            for art in applescript_artifacts:
                art_type = art.get("type")
                if art_type == "app_opened":
                    details = f"Target App: [bold yellow]{art.get('app')}[/bold yellow]\nExecuted Script:\n{art.get('script')}"
                    as_table.add_row("Open App", details)
                elif art_type == "app_closed":
                    details = f"Target App: [bold yellow]{art.get('app')}[/bold yellow]\nExecuted Script:\n{art.get('script')}"
                    as_table.add_row("Close App", details)
                elif art_type == "app_activated":
                    details = f"Target App: [bold yellow]{art.get('app')}[/bold yellow]\nExecuted Script:\n{art.get('script')}"
                    as_table.add_row("Activate App", details)
                elif art_type == "url_opened":
                    details = f"URL: [bold green]{art.get('url')}[/bold green]\nExecuted Script:\n{art.get('script')}"
                    as_table.add_row("Open URL", details)
            console.print(as_table)

        # 6.8 macOS Unified Orchestrator Debug Info (when applicable)
        mac_artifacts = [a for a in artifacts if a.get("source") == "mac"]
        if mac_artifacts:
            mac_table = Table(title="macOS Unified Orchestration (MacTool)", border_style="bold blue", show_header=True)
            mac_table.add_column("Action", style="bold cyan")
            mac_table.add_column("Strategy", style="bold green")
            mac_table.add_column("Attempts / Fallbacks", style="white")
            mac_table.add_column("Result Details", style="white")
            
            for art in mac_artifacts:
                action = art.get("action") or art.get("type", "N/A")
                strategy = art.get("strategy") or "N/A"
                res_dict = art.get("result") or {}
                
                # Format attempts/fallbacks
                attempts = res_dict.get("attempts", [])
                attempts_str = ""
                for attempt in attempts:
                    att_strategy = attempt.get("strategy")
                    att_success = "[green]Success[/green]" if attempt.get("success") else "[red]Failed[/red]"
                    att_err = f" (Error: {attempt.get('error')})" if not attempt.get("success") and attempt.get("error") else ""
                    attempts_str += f"- {att_strategy}: {att_success}{att_err}\n"
                attempts_str = attempts_str.strip()
                
                # Format result details
                result_str = f"Success: {res_dict.get('success')}\n"
                if "message" in res_dict:
                    result_str += f"Msg: {res_dict.get('message')}\n"
                elif "error" in res_dict:
                    result_str += f"Err: {res_dict.get('error')}\n"
                for k, v in res_dict.items():
                    if k not in ["success", "message", "error", "attempts", "strategy"]:
                        result_str += f"{k}: {v}\n"
                result_str = result_str.strip()
                
                mac_table.add_row(
                    action,
                    strategy,
                    attempts_str,
                    result_str
                )
            console.print(mac_table)

        # 6.9 Computer-Use Agent Live Trace (when applicable)
        if state.get("mode") == "COMPUTER_USE":
            trace_table = Table(title="💻 Computer-Use Observe ➔ Reason ➔ Act Trace", border_style="bold green", show_header=True)
            trace_table.add_column("Iteration", justify="center", style="bold yellow")
            trace_table.add_column("Current Observation", style="cyan")
            trace_table.add_column("Chosen Action", style="magenta")
            trace_table.add_column("Validation Result", style="white")
            trace_table.add_column("Goal Status", style="green")

            iter_str = f"{state.get('iteration_count', 0)} / {state.get('max_iterations', 10)}"
            
            # Format observation summary
            obs_list = state.get("observations", [])
            if obs_list:
                latest_obs = obs_list[-1]
                active_app = latest_obs.get("active_app", "N/A")
                focused_el = latest_obs.get("focused_element")
                focused_str = f"Focused: {focused_el.get('role')} ('{focused_el.get('title')}')" if focused_el else "No focus element"
                ui_tree_lines = latest_obs.get("ui_tree_text", "").splitlines()
                tree_size = len(ui_tree_lines)
                obs_summary = f"App: [bold]{active_app}[/bold]\n{focused_str}\nTree elements: {tree_size}"
            else:
                obs_summary = "No observations collected yet."

            # Format chosen action
            plan_steps = state.get("plan", [])
            if plan_steps and state.get("current_step") == 0:
                step_val = plan_steps[0]
                action_str = f"{step_val.get('tool')}:{step_val.get('action')}\nParams: {json.dumps(step_val.get('parameters', {}))}"
            else:
                action_str = "No active action planned."

            # Format validation result
            executed = state.get("executed_steps", [])
            if executed:
                last_exec = executed[-1]
                res_val = last_exec.get("result", {})
                val_err = state.get("validation_error")
                if val_err and not val_err.get("success"):
                    val_str = f"[red]Validation Failed[/red]\nErr: {val_err.get('message')}"
                else:
                    val_str = "[green]Validation Passed[/green]" if res_val.get("success") else f"[red]Execution Failed[/red]\nErr: {res_val.get('error')}"
            else:
                val_str = "N/A"

            # Format goal status
            goal_status_str = state.get("goal_status") or "Checking goal status..."

            trace_table.add_row(
                iter_str,
                obs_summary,
                action_str,
                val_str,
                goal_status_str
            )
            console.print(trace_table)

        # Check for applescript-specific errors
        as_errors = [err for err in errors if any(x in err.lower() for x in ["applescript", "osascript"])]
        if as_errors:
            console.print(Panel("\n".join(as_errors), title="AppleScript Errors", border_style="red"))

        # Check for accessibility-specific errors
        acc_errors = [err for err in errors if any(x in err.lower() for x in ["accessibility", "trusted"])]
        if acc_errors:
            console.print(Panel("\n".join(acc_errors), title="Accessibility Errors", border_style="red"))

        # Check for mac-specific errors
        mac_errors = [err for err in errors if any(x in err.lower() for x in ["mac", "mactool"])]
        if mac_errors:
            console.print(Panel("\n".join(mac_errors), title="macOS Orchestration Errors", border_style="red"))


        # 7. Final Response
        final_resp = state.get("final_response", "")
        if final_resp:
            console.print(Panel(final_resp, title="Final Response", border_style="blue"))
        else:
            console.print("[bold blue]Final Response:[/bold blue] None")

        console.print("[bold magenta]==========================================[/bold magenta]")
        console.print()
    except Exception as e:
        print(f"--- DEBUG INFO ({node_name}) ---")
        print(f"Goal: {state.get('goal')}")
        print(f"Plan: {state.get('plan')}")
        print(f"Current Step: {state.get('current_step')}")
        print(f"Errors: {state.get('errors')}")
        print(f"Artifacts: {state.get('artifacts')}")
        print(f"Executed Steps: {state.get('executed_steps')}")
        print(f"Final Response: {state.get('final_response')}")
        print(f"Debug Print Error: {str(e)}")
        print("----------------------")
