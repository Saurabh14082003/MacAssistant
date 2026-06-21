import subprocess
from typing import Dict, Any
from AppKit import NSWorkspace

class AppleScriptTool:
    """
    AppleScriptTool for executing AppleScript (osascript) commands on macOS.
    Serves as a deterministic fallback layer for macOS actions like launching,
    activating, quitting apps, and opening URLs.
    """
    
    def run_script(self, script: str) -> Dict[str, Any]:
        """
        Executes a raw AppleScript script using osascript subprocess.
        """
        try:
            res = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=10
            )
            return {
                "success": res.returncode == 0,
                "stdout": res.stdout.strip(),
                "stderr": res.stderr.strip(),
                "exit_code": res.returncode
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "AppleScript execution timed out.",
                "exit_code": -1
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to run AppleScript: {str(e)}",
                "exit_code": -1
            }

    def open_app(self, app_name: str) -> Dict[str, Any]:
        """
        Launches / activates the application.
        """
        if not app_name:
            return {"success": False, "error": "Application name is required."}
        
        script = f'tell application "{app_name}"\n    activate\nend tell'
        res = self.run_script(script)
        if res.get("success"):
            return {
                "success": True,
                "script": script,
                "message": f"Successfully opened and activated app '{app_name}'."
            }
        return {
            "success": False,
            "script": script,
            "error": res.get("stderr") or res.get("error", "Unknown AppleScript error.")
        }

    def close_app(self, app_name: str) -> Dict[str, Any]:
        """
        Quits the application.
        """
        if not app_name:
            return {"success": False, "error": "Application name is required."}
        
        script = f'tell application "{app_name}"\n    quit\nend tell'
        res = self.run_script(script)
        if res.get("success"):
            return {
                "success": True,
                "script": script,
                "message": f"Successfully closed app '{app_name}'."
            }
        return {
            "success": False,
            "script": script,
            "error": res.get("stderr") or res.get("error", "Unknown AppleScript error.")
        }

    def activate_app(self, app_name: str) -> Dict[str, Any]:
        """
        Brings the application to the foreground.
        """
        if not app_name:
            return {"success": False, "error": "Application name is required."}
        
        script = f'tell application "{app_name}"\n    activate\nend tell'
        res = self.run_script(script)
        if res.get("success"):
            return {
                "success": True,
                "script": script,
                "message": f"Successfully activated and foregrounded app '{app_name}'."
            }
        return {
            "success": False,
            "script": script,
            "error": res.get("stderr") or res.get("error", "Unknown AppleScript error.")
        }

    def open_url(self, url: str) -> Dict[str, Any]:
        """
        Opens a URL in Chrome if active; otherwise opens in default browser.
        """
        if not url:
            return {"success": False, "error": "URL parameter is required."}
            
        frontmost_app = NSWorkspace.sharedWorkspace().frontmostApplication()
        is_chrome_active = False
        if frontmost_app and frontmost_app.localizedName() == "Google Chrome":
            is_chrome_active = True
            
        if is_chrome_active:
            script = f'tell application "Google Chrome"\n    open location "{url}"\n    activate\nend tell'
        else:
            script = f'open location "{url}"'
            
        res = self.run_script(script)
        if res.get("success"):
            return {
                "success": True,
                "script": script,
                "message": f"Successfully opened URL '{url}' in browser."
            }
        return {
            "success": False,
            "script": script,
            "error": res.get("stderr") or res.get("error", "Unknown AppleScript error.")
        }

    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Routes the action to the appropriate method.
        Designed to easily support future actions like create_new_tab,
        new_finder_window, open_system_settings, minimize_window, maximize_window.
        """
        try:
            if action == "open_app":
                return self.open_app(parameters["app_name"])
            elif action == "close_app":
                return self.close_app(parameters["app_name"])
            elif action == "activate_app":
                return self.activate_app(parameters["app_name"])
            elif action == "open_url":
                return self.open_url(parameters["url"])
            # Future actions:
            # elif action == "create_new_tab":
            #     return self.create_new_tab(parameters)
            # elif action == "new_finder_window":
            #     return self.new_finder_window(parameters)
            # elif action == "open_system_settings":
            #     return self.open_system_settings(parameters)
            # elif action == "minimize_window":
            #     return self.minimize_window(parameters["app_name"])
            # elif action == "maximize_window":
            #     return self.maximize_window(parameters["app_name"])
            else:
                return {"success": False, "error": f"Unknown action: '{action}'"}
        except KeyError as e:
            return {"success": False, "error": f"Missing required parameter: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"Unhandled error: {str(e)}"}
