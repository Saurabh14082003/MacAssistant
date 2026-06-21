import os
import sys
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

# Import graph compiler
from graph import create_agent_graph

console = Console()

def print_banner():
    """Prints a premium terminal banner."""
    console.print()
    console.print(Panel(
        "[bold cyan]🤖 LANGGRAPH FILESYSTEM AGENT[/bold cyan]\n"
        "[dim]A precise, production-style CLI assistant running on LangGraph[/dim]",
        border_style="cyan",
        title="[bold white]Agent Core v1.0[/bold white]",
        title_align="right"
    ))
    console.print()

def check_environment():
    """Checks for required API keys and prompts setup instruction if missing."""
    load_dotenv()
    from planner import is_valid_key
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    groq_key = os.environ.get("GROQ_API_KEY")
    ollama_model = os.environ.get("OLLAMA_MODEL")
    
    # Filter out placeholders
    gemini_ok = is_valid_key(gemini_key)
    openai_ok = is_valid_key(openai_key)
    groq_ok = is_valid_key(groq_key)
    ollama_ok = is_valid_key(ollama_model)
    
    if not gemini_ok and not openai_ok and not groq_ok and not ollama_ok:
        console.print(Panel(
            "[bold red]CRITICAL: LLM Configuration Missing![/bold red]\n\n"
            "This agent requires a local Ollama model configuration or an LLM API key to plan operations.\n"
            "Please set one of the following environment variables in your [bold].env[/bold] file:\n"
            "  • [bold]OLLAMA_MODEL[/bold] (e.g., llama3.2:3b)\n"
            "  • [bold]GEMINI_API_KEY[/bold]\n"
            "  • [bold]OPENAI_API_KEY[/bold]\n"
            "  • [bold]GROQ_API_KEY[/bold]",
            title="Environment Setup Required",
            border_style="red"
        ))
        sys.exit(1)

def print_plan(plan):
    """Outputs the plan in a clear table format."""
    if not plan:
        console.print("[bold red]❌ Plan generation returned no steps.[/bold red]")
        return
        
    table = Table(title="[bold blue]📋 Generated Plan[/bold blue]", border_style="blue")
    table.add_column("Step", style="bold yellow", justify="center")
    table.add_column("Tool", style="magenta")
    table.add_column("Action", style="green")
    table.add_column("Parameters", style="white")
    
    for i, step in enumerate(plan):
        params_str = ", ".join(f"[yellow]{k}[/yellow]={repr(v)}" for k, v in step.get("parameters", {}).items())
        table.add_row(str(i + 1), step.get("tool"), step.get("action"), params_str)
        
    console.print(table)
    console.print()

def print_execution_result(executed_step):
    """Prints individual step execution logs."""
    step_idx = executed_step.get("step_index")
    step = executed_step.get("step", {})
    result = executed_step.get("result", {})
    
    action = step.get("action")
    success = result.get("success", False)
    
    if success:
        msg = f"[bold green]✔[/bold green] [bold white]Step {step_idx + 1} ({action}) completed.[/bold white]\n"
        if "content" in result:
            msg += f"   [dim]Content:[/dim] [yellow]{repr(result['content'])}[/yellow]"
        else:
            msg += f"   [dim]Result:[/dim] {result.get('message', '')}"
        console.print(Panel(msg, border_style="green", title="Execution Result"))
    else:
        err = result.get("error", "No details provided.")
        msg = f"[bold red]✘[/bold red] [bold white]Step {step_idx + 1} ({action}) failed.[/bold white]\n   [red]Error:[/red] {err}"
        console.print(Panel(msg, border_style="red", title="Execution Result"))
    console.print()

def print_validation_result(node_updates):
    """Prints step validation status."""
    status = node_updates.get("status")
    errors = node_updates.get("errors", [])
    
    if status == "SUCCESS":
        console.print(Panel("[bold green]✔ Step validation passed successfully.[/bold green]", border_style="green", title="Validation Result"))
    elif status == "FAILED":
        err_msg = errors[-1] if errors else "No validation logs."
        console.print(Panel(f"[bold red]✘ Step validation failed.[/bold red]\n   [red]Reason:[/red] {err_msg}", border_style="red", title="Validation Result"))
    elif status == "RUNNING":
        console.print(Panel("[bold yellow]✔ Step validation passed. Advancing to next plan step...[/bold yellow]", border_style="yellow", title="Validation Result"))
    console.print()

def run_agent():
    print_banner()
    check_environment()
    
    # Prompt the user for their goal
    goal = Prompt.ask("[bold white]Enter your goal[/bold white]")
    console.print()
    
    if not goal.strip():
        console.print("[bold red]Error: Goal cannot be empty.[/bold red]")
        return

    # Compile the LangGraph application
    app = create_agent_graph()
    
    # Track final states
    final_status = "FAILED"
    final_errors = []
    final_plan = []
    final_executed = []
    final_response_text = ""

    # Stream the graph execution
    try:
        with console.status("[bold yellow]Running LangGraph workflow...", spinner="arc") as status:
            for chunk in app.stream({"goal": goal}, stream_mode="updates"):
                for node_name, updates in chunk.items():
                    # Save state changes
                    if "status" in updates:
                        final_status = updates["status"]
                    if "errors" in updates:
                        final_errors = updates["errors"]
                    if "plan" in updates:
                        final_plan = updates["plan"]
                    if "executed_steps" in updates:
                        final_executed = updates["executed_steps"]
                    if "final_response" in updates:
                        final_response_text = updates["final_response"]
                    
                    # Render node updates live
                    if node_name == "planner":
                        if updates.get("status") == "FAILED":
                            status.update("[bold red]Planning failed.")
                        else:
                            req_type = updates.get("request_type", "TOOL")
                            if req_type == "NO_TOOL":
                                status.update("[bold green]Conversational request. Responding...")
                            else:
                                status.update("[bold green]Plan generated. Executing...")
                                print_plan(updates.get("plan", []))
                            
                    elif node_name == "executor":
                        exec_steps = updates.get("executed_steps", [])
                        if exec_steps:
                            status.update(f"[bold yellow]Executing step {len(exec_steps)}...")
                            print_execution_result(exec_steps[-1])
                            
                    elif node_name == "validator":
                        status.update("[bold cyan]Validating execution outcome...")
                        print_validation_result(updates)
                        
                    elif node_name == "response_generator":
                        status.update("[bold green]Synthesizing final response...")
    finally:
        # Gracefully release browser resources
        try:
            from tools.browser_tool import BrowserTool
            BrowserTool().close()
        except Exception:
            pass

    # Print Final Status block
    if final_status == "SUCCESS":
        console.print(Panel(
            f"[bold green]🎉 SUCCESS: Goal completed successfully![/bold green]\n"
            f"[dim]Steps executed: {len(final_executed)}[/dim]\n\n"
            f"[bold white]Final Response:[/bold white]\n{final_response_text}",
            border_style="green",
            title="Final Status"
        ))
    else:
        err_summary = "\n".join(f"  • {e}" for e in final_errors) if final_errors else "  • Unexpected workflow termination."
        console.print(Panel(
            f"[bold red]❌ FAILED: Agent was unable to complete the goal.[/bold red]\n\n"
            f"[bold white]Logged Errors:[/bold white]\n{err_summary}",
            border_style="red",
            title="Final Status"
        ))

if __name__ == "__main__":
    try:
        run_agent()
    except KeyboardInterrupt:
        try:
            from tools.browser_tool import BrowserTool
            BrowserTool().close()
        except Exception:
            pass
        console.print("\n[bold yellow]Agent run aborted by user.[/bold yellow]")
        sys.exit(0)
