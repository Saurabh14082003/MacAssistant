import subprocess
import time
from typing import Dict, Any, List
from AppKit import NSWorkspace
from tools.accessibility_tool import AccessibilityTool
from tools.applescript_tool import AppleScriptTool

class MacTool:
    """
    MacTool orchestrator that acts as the single unified interface for all macOS operations.
    It executes actions by running them through predefined strategies in order of preference:
    Native Command -> AppleScript -> Accessibility -> Vision (placeholder).
    """

    def __init__(self):
        self.accessibility_tool = AccessibilityTool()
        self.applescript_tool = AppleScriptTool()

    def open_app(self, app_name: str) -> Dict[str, Any]:
        """
        Launches / opens an application.
        Strategies: Native (open -a) -> AppleScript -> Accessibility (AppKit activate if running) -> Vision.
        """
        attempts = []

        # 1. Native command
        try:
            res = subprocess.run(["open", "-a", app_name], capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                attempts.append({"strategy": "native_command", "success": True})
                return {
                    "success": True,
                    "strategy": "native_command",
                    "attempts": attempts,
                    "message": f"Successfully opened app '{app_name}' via native command."
                }
            else:
                attempts.append({
                    "strategy": "native_command",
                    "success": False,
                    "error": res.stderr.strip() or f"Exit code {res.returncode}"
                })
        except Exception as e:
            attempts.append({"strategy": "native_command", "success": False, "error": str(e)})

        # 2. AppleScript
        try:
            res = self.applescript_tool.open_app(app_name)
            if res.get("success"):
                attempts.append({"strategy": "applescript", "success": True, "script": res.get("script")})
                return {
                    "success": True,
                    "strategy": "applescript",
                    "attempts": attempts,
                    "script": res.get("script"),
                    "message": res.get("message")
                }
            else:
                attempts.append({
                    "strategy": "applescript",
                    "success": False,
                    "error": res.get("error") or "AppleScript failed"
                })
        except Exception as e:
            attempts.append({"strategy": "applescript", "success": False, "error": str(e)})

        # 3. Accessibility / AppKit (if running, activate it)
        try:
            running_apps = NSWorkspace.sharedWorkspace().runningApplications()
            app_found = None
            for app in running_apps:
                if app.localizedName() and app.localizedName().lower() == app_name.lower():
                    app_found = app
                    break
            if app_found:
                app_found.activateWithOptions_(1)  # NSApplicationActivateIgnoringOtherApps
                attempts.append({"strategy": "accessibility", "success": True})
                return {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                    "message": f"App '{app_name}' was already running; activated via Accessibility/AppKit."
                }
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": f"App '{app_name}' is not currently running. Accessibility cannot launch new apps."
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        # 4. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to open app '{app_name}' using all available strategies."
        }

    def close_app(self, app_name: str) -> Dict[str, Any]:
        """
        Closes / quits an application.
        Strategies: AppleScript -> Native command (pkill -x) -> Vision.
        """
        attempts = []

        # 1. AppleScript
        try:
            res = self.applescript_tool.close_app(app_name)
            if res.get("success"):
                attempts.append({"strategy": "applescript", "success": True, "script": res.get("script")})
                return {
                    "success": True,
                    "strategy": "applescript",
                    "attempts": attempts,
                    "script": res.get("script"),
                    "message": res.get("message")
                }
            else:
                attempts.append({
                    "strategy": "applescript",
                    "success": False,
                    "error": res.get("error") or "AppleScript failed"
                })
        except Exception as e:
            attempts.append({"strategy": "applescript", "success": False, "error": str(e)})

        # 2. Native command (pkill)
        try:
            res = subprocess.run(["pkill", "-x", app_name], capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                attempts.append({"strategy": "native_command", "success": True})
                return {
                    "success": True,
                    "strategy": "native_command",
                    "attempts": attempts,
                    "message": f"Successfully closed app '{app_name}' via native command (pkill)."
                }
            else:
                attempts.append({
                    "strategy": "native_command",
                    "success": False,
                    "error": res.stderr.strip() or f"Exit code {res.returncode}"
                })
        except Exception as e:
            attempts.append({"strategy": "native_command", "success": False, "error": str(e)})

        # 3. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to close app '{app_name}' using all available strategies."
        }

    def activate_app(self, app_name: str) -> Dict[str, Any]:
        """
        Brings an application to the foreground.
        Strategies: AppleScript -> Accessibility (AppKit activate if running) -> Vision.
        """
        attempts = []

        # 1. AppleScript
        try:
            res = self.applescript_tool.activate_app(app_name)
            if res.get("success"):
                attempts.append({"strategy": "applescript", "success": True, "script": res.get("script")})
                return {
                    "success": True,
                    "strategy": "applescript",
                    "attempts": attempts,
                    "script": res.get("script"),
                    "message": res.get("message")
                }
            else:
                attempts.append({
                    "strategy": "applescript",
                    "success": False,
                    "error": res.get("error") or "AppleScript failed"
                })
        except Exception as e:
            attempts.append({"strategy": "applescript", "success": False, "error": str(e)})

        # 2. Accessibility / AppKit (activate if running)
        try:
            running_apps = NSWorkspace.sharedWorkspace().runningApplications()
            app_found = None
            for app in running_apps:
                if app.localizedName() and app.localizedName().lower() == app_name.lower():
                    app_found = app
                    break
            if app_found:
                app_found.activateWithOptions_(1)  # NSApplicationActivateIgnoringOtherApps
                attempts.append({"strategy": "accessibility", "success": True})
                return {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                    "message": f"Successfully activated app '{app_name}' via Accessibility/AppKit."
                }
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": f"App '{app_name}' is not currently running."
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        # 3. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to activate app '{app_name}' using all available strategies."
        }

    def open_url(self, url: str) -> Dict[str, Any]:
        """
        Opens a URL in Chrome if active; otherwise default browser.
        Strategies: AppleScript -> Native open command -> Vision.
        """
        attempts = []

        # 1. AppleScript
        try:
            res = self.applescript_tool.open_url(url)
            if res.get("success"):
                attempts.append({"strategy": "applescript", "success": True, "script": res.get("script")})
                return {
                    "success": True,
                    "strategy": "applescript",
                    "attempts": attempts,
                    "script": res.get("script"),
                    "message": res.get("message")
                }
            else:
                attempts.append({
                    "strategy": "applescript",
                    "success": False,
                    "error": res.get("error") or "AppleScript failed"
                })
        except Exception as e:
            attempts.append({"strategy": "applescript", "success": False, "error": str(e)})

        # 2. Native open command
        try:
            res = subprocess.run(["open", url], capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                attempts.append({"strategy": "native_command", "success": True})
                return {
                    "success": True,
                    "strategy": "native_command",
                    "attempts": attempts,
                    "message": f"Successfully opened URL '{url}' via native open command."
                }
            else:
                attempts.append({
                    "strategy": "native_command",
                    "success": False,
                    "error": res.stderr.strip() or f"Exit code {res.returncode}"
                })
        except Exception as e:
            attempts.append({"strategy": "native_command", "success": False, "error": str(e)})

        # 3. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to open URL '{url}' using all available strategies."
        }

    def find_element(self, query: str) -> Dict[str, Any]:
        """
        Searches for UI elements matching query.
        Strategies: Accessibility -> Vision.
        """
        attempts = []

        # 1. Accessibility
        try:
            res = self.accessibility_tool.find_element(query)
            if res.get("success"):
                attempts.append({"strategy": "accessibility", "success": True})
                out = {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                }
                out.update(res)
                return out
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": res.get("error") or "Element not found"
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        # 2. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to find element matching '{query}' using all available strategies."
        }

    def click_element(self, identifier: str) -> Dict[str, Any]:
        """
        Clicks element matching identifier.
        Strategies: Accessibility -> Vision.
        """
        attempts = []

        # 1. Accessibility
        try:
            res = self.accessibility_tool.click_element(identifier)
            if res.get("success"):
                attempts.append({"strategy": "accessibility", "success": True})
                out = {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                }
                out.update(res)
                return out
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": res.get("error") or "Click failed"
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        # 2. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to click element '{identifier}' using all available strategies."
        }

    def type_text(self, text: str) -> Dict[str, Any]:
        """
        Types text into focused field.
        Strategies: Accessibility -> Vision.
        """
        attempts = []

        # 1. Accessibility
        try:
            res = self.accessibility_tool.type_text(text)
            if res.get("success"):
                attempts.append({"strategy": "accessibility", "success": True})
                out = {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                }
                out.update(res)
                return out
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": res.get("error") or "Type text failed"
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        # 2. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": "Failed to type text using all available strategies."
        }

    def press_key(self, key: str) -> Dict[str, Any]:
        """
        Sends keyboard event.
        Strategies: Accessibility -> Vision.
        """
        attempts = []

        # 1. Accessibility
        try:
            res = self.accessibility_tool.press_key(key)
            if res.get("success"):
                attempts.append({"strategy": "accessibility", "success": True})
                out = {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                }
                out.update(res)
                return out
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": res.get("error") or "Press key failed"
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        # 2. Vision fallback placeholder
        attempts.append({
            "strategy": "vision",
            "success": False,
            "error": "Vision fallback strategy is not implemented yet (placeholder)."
        })

        return {
            "success": False,
            "attempts": attempts,
            "error": f"Failed to press key '{key}' using all available strategies."
        }

    def get_ui_tree(self) -> Dict[str, Any]:
        """
        Retrieves application UI Tree.
        """
        attempts = []
        try:
            res = self.accessibility_tool.get_ui_tree()
            if res.get("success"):
                attempts.append({"strategy": "accessibility", "success": True})
                out = {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                }
                out.update(res)
                return out
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": res.get("error") or "Failed to get UI tree"
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        return {
            "success": False,
            "attempts": attempts,
            "error": "Failed to get UI tree using all available strategies."
        }

    def get_focused_element(self) -> Dict[str, Any]:
        """
        Retrieves currently focused element.
        """
        attempts = []
        try:
            res = self.accessibility_tool.get_focused_element()
            if res.get("success"):
                attempts.append({"strategy": "accessibility", "success": True})
                out = {
                    "success": True,
                    "strategy": "accessibility",
                    "attempts": attempts,
                }
                out.update(res)
                return out
            else:
                attempts.append({
                    "strategy": "accessibility",
                    "success": False,
                    "error": res.get("error") or "Failed to get focused element"
                })
        except Exception as e:
            attempts.append({"strategy": "accessibility", "success": False, "error": str(e)})

        return {
            "success": False,
            "attempts": attempts,
            "error": "Failed to get focused element using all available strategies."
        }

    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Primary execution entry point for MacTool. Routes actions to appropriate methods.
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
            elif action == "find_element":
                return self.find_element(parameters["query"])
            elif action == "click_element":
                return self.click_element(parameters["identifier"])
            elif action == "type_text":
                return self.type_text(parameters["text"])
            elif action == "press_key":
                return self.press_key(parameters["key"])
            elif action == "get_ui_tree":
                return self.get_ui_tree()
            elif action == "get_focused_element":
                return self.get_focused_element()
            else:
                return {"success": False, "error": f"Unknown action: '{action}'"}
        except KeyError as e:
            return {"success": False, "error": f"Missing required parameter: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"Unhandled error in MacTool execute: {str(e)}"}
