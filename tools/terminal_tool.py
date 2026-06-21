import subprocess
from typing import Dict, Any

class TerminalTool:
    """
    TerminalTool for executing terminal/shell commands.
    
    WARNING: Command execution is unrestricted. This tool allows execution of arbitrary
    shell commands and should be secured (e.g., sandboxing, command restrictions, or
    user approval workflows) before production use.
    """
    
    def run_command(self, command: str) -> Dict[str, Any]:
        """
        Executes a shell command and returns the outcome.
        """
        try:
            # Execute command as requested
            res = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True
            )
            return {
                "success": res.returncode == 0,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "exit_code": res.returncode
            }
        except Exception as e:
            return {
                "success": False,
                "stdout": "",
                "stderr": str(e),
                "exit_code": -1
            }

    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Routes the action to the appropriate method.
        """
        if action == "run_command":
            return self.run_command(parameters.get("command", ""))
        return {"success": False, "error": f"Unknown action: '{action}'"}
