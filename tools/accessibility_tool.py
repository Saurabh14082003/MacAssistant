import os
import sys
import difflib
from typing import Dict, Any, List, Optional, Tuple
from ApplicationServices import (
    AXUIElementCreateSystemWide,
    AXUIElementCopyAttributeValue,
    AXUIElementPerformAction,
    AXUIElementSetAttributeValue,
    AXUIElementCreateApplication,
    AXIsProcessTrusted
)
from AppKit import NSWorkspace
import Quartz

class AccessibilityTool:
    """
    macOS Accessibility API (AXUIElement) Tool V2.
    Provides inspection, focus identification, clicking, text entry, ranked searching, and native key simulation.
    """

    def _get_attribute(self, element: Any, attribute_name: str) -> Any:
        """Retrieves the value of a specific accessibility attribute."""
        try:
            error, value = AXUIElementCopyAttributeValue(element, attribute_name, None)
            if error == 0:
                return value
        except Exception:
            pass
        return None

    def _get_focused_application_element(self) -> Tuple[Optional[Any], Optional[str]]:
        """
        Retrieves the focused application's AXUIElement.
        Tries AXFocusedApplication attribute, falling back to NSWorkspace frontmostApplication.
        """
        system_wide = AXUIElementCreateSystemWide()
        
        # 1. Try AXFocusedApplication attribute
        error, focused_app = AXUIElementCopyAttributeValue(system_wide, "AXFocusedApplication", None)
        if error == 0 and focused_app:
            # Try to get the name
            name = self._get_attribute(focused_app, "AXTitle")
            if not name:
                workspace = NSWorkspace.sharedWorkspace()
                app = workspace.frontmostApplication()
                if app:
                    name = app.localizedName()
            return focused_app, name

        # 2. Fallback to NSWorkspace frontmostApplication PID
        workspace = NSWorkspace.sharedWorkspace()
        frontmost_app = workspace.frontmostApplication()
        if frontmost_app:
            pid = frontmost_app.processIdentifier()
            app_element = AXUIElementCreateApplication(pid)
            if app_element:
                return app_element, frontmost_app.localizedName()

        return None, None

    def get_focused_element(self) -> Dict[str, Any]:
        """
        Retrieves information about the currently focused UI element.
        """
        if not AXIsProcessTrusted():
            return {
                "success": False,
                "error": "Application is not trusted for macOS Accessibility. Grant permissions in System Settings."
            }

        try:
            app_element, app_name = self._get_focused_application_element()
            if not app_element:
                return {"success": False, "error": "Could not identify focused application."}

            # Query AXFocusedUIElement within the focused application
            error, focused_el = AXUIElementCopyAttributeValue(app_element, "AXFocusedUIElement", None)
            if error != 0 or not focused_el:
                # Fallback: if no focused UI element, use the application element itself
                focused_el = app_element

            role = self._get_attribute(focused_el, "AXRole") or "Unknown"
            title = self._get_attribute(focused_el, "AXTitle") or ""
            value = self._get_attribute(focused_el, "AXValue")
            value_str = str(value) if value is not None else ""

            return {
                "success": True,
                "element": {
                    "role": role,
                    "title": title,
                    "value": value_str,
                    "app_name": app_name or "Unknown"
                },
                "message": f"Focused Application: '{app_name or 'Unknown'}', Role: '{role}', Title: '{title}', Value: '{value_str}'."
            }
        except Exception as e:
            return {"success": False, "error": f"Error retrieving focused element: {str(e)}"}

    def get_ui_tree(self, max_depth: int = 3) -> Dict[str, Any]:
        """
        Builds a simplified UI accessibility tree of the focused application.
        """
        if not AXIsProcessTrusted():
            return {
                "success": False,
                "error": "Application is not trusted for macOS Accessibility. Grant permissions in System Settings."
            }

        try:
            app_element, app_name = self._get_focused_application_element()
            if not app_element:
                return {"success": False, "error": "Could not identify focused application."}

            element_counter = [0]
            tree = self._build_tree(app_element, current_depth=0, max_depth=max_depth, element_counter=element_counter)
            
            if not tree:
                return {"success": False, "error": "Failed to traverse UI elements."}

            tree_text_lines = self._format_ui_tree_text(tree, prefix="", is_last=True, is_root=True)
            tree_text = "\n".join(tree_text_lines)

            return {
                "success": True,
                "tree": tree,
                "tree_text": tree_text,
                "message": f"Successfully retrieved UI tree for '{app_name or 'Unknown'}'. Total elements: {element_counter[0]}."
            }
        except Exception as e:
            return {"success": False, "error": f"Error retrieving UI tree: {str(e)}"}

    def _build_tree(self, element: Any, current_depth: int, max_depth: int, element_counter: List[int]) -> Optional[Dict[str, Any]]:
        if element_counter[0] > 150:  # Avoid excessive traversal / huge trees
            return None
        if current_depth > max_depth:
            return None

        role = self._get_attribute(element, "AXRole") or ""
        # Skip certain system-wide or empty container elements if necessary, but keep the structure
        if not role:
            return None

        title = self._get_attribute(element, "AXTitle") or ""
        description = self._get_attribute(element, "AXDescription") or ""
        identifier = self._get_attribute(element, "AXIdentifier") or ""
        value = self._get_attribute(element, "AXValue")
        value_str = str(value) if value is not None else ""

        element_counter[0] += 1

        node = {
            "role": role,
            "title": title,
            "description": description,
            "identifier": identifier,
            "value": value_str,
            "children": []
        }

        error, children = AXUIElementCopyAttributeValue(element, "AXChildren", None)
        if error == 0 and children:
            for child in children:
                child_node = self._build_tree(child, current_depth + 1, max_depth, element_counter)
                if child_node:
                    node["children"].append(child_node)

        return node

    def _format_ui_tree_text(self, node: Dict[str, Any], prefix: str = "", is_last: bool = True, is_root: bool = True) -> List[str]:
        role = node.get("role", "Element")
        title = node.get("title", "")
        description = node.get("description", "")
        identifier = node.get("identifier", "")

        label = title or description or identifier or ""
        role_short = role.replace("AX", "")

        node_str = f"{role_short}"
        if label:
            node_str += f": {label}"

        if is_root:
            result = [node_str]
            next_prefix = ""
        else:
            marker = "└─ " if is_last else "├─ "
            result = [prefix + marker + node_str]
            next_prefix = prefix + ("   " if is_last else "│  ")

        children = node.get("children", [])
        for i, child in enumerate(children):
            child_is_last = (i == len(children) - 1)
            result.extend(self._format_ui_tree_text(child, next_prefix, child_is_last, False))

        return result

    def click_element(self, identifier: str) -> Dict[str, Any]:
        """
        Finds a visible accessibility element matching 'identifier' and clicks it using AXPress.
        """
        if not AXIsProcessTrusted():
            return {
                "success": False,
                "error": "Application is not trusted for macOS Accessibility. Grant permissions in System Settings."
            }

        if not identifier:
            return {"success": False, "error": "Identifier parameter is required."}

        try:
            app_element, app_name = self._get_focused_application_element()
            if not app_element:
                return {"success": False, "error": "Could not identify focused application."}

            best_element, score = self._find_matching_element(app_element, identifier.lower())
            if not best_element or score <= 0:
                return {"success": False, "error": f"Could not find any UI element matching '{identifier}'."}

            role = self._get_attribute(best_element, "AXRole") or "Unknown"
            title = self._get_attribute(best_element, "AXTitle") or ""

            # Attempt AXPress
            error = AXUIElementPerformAction(best_element, "AXPress")
            if error == 0:
                return {
                    "success": True,
                    "clicked_element_details": {
                        "role": role,
                        "title": title
                    },
                    "message": f"Successfully clicked {role} element '{title}' via AXPress."
                }

            # Attempt AXPick fallback (common for dropdown menus, list items, etc.)
            error_pick = AXUIElementPerformAction(best_element, "AXPick")
            if error_pick == 0:
                return {
                    "success": True,
                    "clicked_element_details": {
                        "role": role,
                        "title": title
                    },
                    "message": f"Successfully clicked {role} element '{title}' via AXPick fallback."
                }

            return {
                "success": False,
                "error": f"Failed to perform click on {role} '{title}'. AXPress error: {error}, AXPick error: {error_pick}."
            }
        except Exception as e:
            return {"success": False, "error": f"Error clicking element: {str(e)}"}

    def _find_matching_element(self, element: Any, target_lower: str, best_match: Any = None, best_score: int = -1) -> Tuple[Any, int]:
        title = self._get_attribute(element, "AXTitle")
        description = self._get_attribute(element, "AXDescription")
        identifier = self._get_attribute(element, "AXIdentifier")

        score = -1
        # Match scores:
        if title and title.lower() == target_lower:
            score = 100
        elif identifier and identifier.lower() == target_lower:
            score = 90
        elif description and description.lower() == target_lower:
            score = 80
        elif title and target_lower in title.lower():
            score = 50
        elif identifier and target_lower in identifier.lower():
            score = 40
        elif description and target_lower in description.lower():
            score = 30

        if score > best_score:
            best_score = score
            best_match = element

        # Recursively search children
        error, children = AXUIElementCopyAttributeValue(element, "AXChildren", None)
        if error == 0 and children:
            for child in children:
                match, child_score = self._find_matching_element(child, target_lower, best_match, best_score)
                if child_score > best_score:
                    best_score = child_score
                    best_match = match

        return best_match, best_score

    def type_text(self, text: str) -> Dict[str, Any]:
        """
        Types the given text into the currently focused text field using native Accessibility APIs.
        """
        if not AXIsProcessTrusted():
            return {
                "success": False,
                "error": "Application is not trusted for macOS Accessibility. Grant permissions in System Settings."
            }

        try:
            app_element, app_name = self._get_focused_application_element()
            if not app_element:
                return {"success": False, "error": "Could not identify focused application."}

            error, focused_el = AXUIElementCopyAttributeValue(app_element, "AXFocusedUIElement", None)
            if error != 0 or not focused_el:
                return {"success": False, "error": "No focused UI element found to type into."}

            role = self._get_attribute(focused_el, "AXRole") or "Unknown"
            title = self._get_attribute(focused_el, "AXTitle") or ""
            before_val = self._get_attribute(focused_el, "AXValue")
            before_val_str = str(before_val) if before_val is not None else ""

            # Type text using AXValue set
            error_set = AXUIElementSetAttributeValue(focused_el, "AXValue", text)
            if error_set == 0:
                after_val = self._get_attribute(focused_el, "AXValue")
                after_val_str = str(after_val) if after_val is not None else ""
                
                return {
                    "success": True,
                    "before_value": before_val_str,
                    "after_value": after_val_str,
                    "message": f"Successfully entered text into {role} '{title}'."
                }

            return {
                "success": False,
                "error": f"Failed to set value on focused {role} '{title}'. AXUIElementSetAttributeValue error: {error_set}."
            }
        except Exception as e:
            return {"success": False, "error": f"Error typing text: {str(e)}"}

    def find_element(self, query: str, max_depth: int = 3) -> Dict[str, Any]:
        """
        Searches the current accessibility tree and locates elements matching a natural-language description.
        Returns a ranked list of matched elements.
        """
        if not AXIsProcessTrusted():
            return {
                "success": False,
                "error": "Application is not trusted for macOS Accessibility. Grant permissions in System Settings."
            }

        if not query:
            return {"success": False, "error": "Query parameter is required."}

        try:
            app_element, app_name = self._get_focused_application_element()
            if not app_element:
                return {"success": False, "error": "Could not identify focused application."}

            element_counter = [0]
            matched_elements = self._traverse_and_score(
                app_element, query, current_depth=0, max_depth=max_depth, element_counter=element_counter
            )

            # Sort matched elements by confidence descending
            matched_elements.sort(key=lambda x: x["confidence"], reverse=True)

            if not matched_elements:
                return {
                    "success": True,
                    "found": False,
                    "matches": [],
                    "message": f"No elements matching '{query}' were found."
                }

            # Extract the best match
            best_match = matched_elements[0]
            
            # Format ranked matches list for JSON (excluding PyObjC element_ref)
            serializable_matches = []
            for item in matched_elements:
                serializable_matches.append({
                    "role": item["role"],
                    "title": item["title"],
                    "description": item["description"],
                    "identifier": item["identifier"],
                    "path": item["path"],
                    "confidence": item["confidence"]
                })

            return {
                "success": True,
                "found": True,
                "role": best_match["role"],
                "title": best_match["title"],
                "description": best_match["description"],
                "identifier": best_match["identifier"],
                "path": best_match["path"],
                "confidence": best_match["confidence"],
                "matches": serializable_matches,
                "message": f"Found element '{best_match['title'] or best_match['role']}' with confidence {best_match['confidence']}."
            }
        except Exception as e:
            return {"success": False, "error": f"Error finding element: {str(e)}"}

    def _traverse_and_score(self, element: Any, query: str, current_depth: int, max_depth: int, element_counter: List[int], path_prefix: str = "") -> List[Dict[str, Any]]:
        if element_counter[0] > 150:
            return []
        if current_depth > max_depth:
            return []

        role = self._get_attribute(element, "AXRole") or ""
        if not role:
            return []

        title = self._get_attribute(element, "AXTitle") or ""
        description = self._get_attribute(element, "AXDescription") or ""
        identifier = self._get_attribute(element, "AXIdentifier") or ""
        value = self._get_attribute(element, "AXValue")
        value_str = str(value) if value is not None else ""

        element_counter[0] += 1

        # Format node path segment
        role_short = role.replace("AX", "")
        label = title or description or identifier or ""
        segment = f"{role_short}:{label}" if label else role_short
        current_path = f"{path_prefix} > {segment}" if path_prefix else segment

        element_dict = {
            "role": role,
            "title": title,
            "description": description,
            "identifier": identifier,
            "value": value_str,
            "path": current_path
        }

        # Score this element
        confidence = self._compute_match_confidence(element_dict, query)
        element_dict["confidence"] = round(confidence, 3)

        results = []
        if confidence > 0.0:
            results.append(element_dict)

        # Traverse children
        error, children = AXUIElementCopyAttributeValue(element, "AXChildren", None)
        if error == 0 and children:
            for child in children:
                child_results = self._traverse_and_score(
                    child, query, current_depth + 1, max_depth, element_counter, current_path
                )
                results.extend(child_results)

        return results

    def _compute_match_confidence(self, element_dict: Dict[str, Any], query: str) -> float:
        query_clean = query.strip().lower()
        terms = query_clean.split()
        if not terms:
            return 0.0

        role = element_dict.get("role", "").lower()
        title = element_dict.get("title", "").lower()
        description = element_dict.get("description", "").lower()
        identifier = element_dict.get("identifier", "").lower()

        # 1. Exact matches
        if query_clean == title:
            return 1.0
        if query_clean == identifier:
            return 0.95
        if query_clean == description:
            return 0.90

        # 2. Fuzzy match on title (e.g. "Search" vs "Search...")
        fuzzy_title_ratio = difflib.SequenceMatcher(None, query_clean, title).ratio()
        if fuzzy_title_ratio > 0.8:
            return fuzzy_title_ratio

        # 3. Substring match and keyword/role overlap
        role_aligned = False
        for term in terms:
            if term in ["button", "btn"] and "button" in role:
                role_aligned = True
            elif term in ["text", "input", "field"] and ("textfield" in role or "textarea" in role):
                role_aligned = True

        # Count content matches
        content_words = set(title.split() + description.split() + identifier.replace("-", " ").replace("_", " ").split())
        matched_words = 0
        for term in terms:
            if term in ["button", "btn", "text", "input", "field", "window", "menu"]:
                continue
            if term in content_words or any(term in w for w in content_words):
                matched_words += 1

        total_non_role_terms = len([t for t in terms if t not in ["button", "btn", "text", "input", "field", "window", "menu"]])
        if total_non_role_terms > 0:
            content_score = matched_words / total_non_role_terms
        else:
            content_score = 0.0

        score = content_score * 0.7
        if role_aligned:
            score += 0.25

        if query_clean in role:
            score = max(score, 0.4)

        return min(max(score, 0.0), 0.99)

    def press_key(self, key: str) -> Dict[str, Any]:
        """
        Sends a keyboard press event (down and up) via macOS native Quartz CGEvent APIs.
        Supports special keys and Cmd shortcuts.
        """
        if not key:
            return {"success": False, "error": "Key parameter is required."}

        # Normalize key representation
        key_norm = key.strip().lower()
        
        # Determine modifiers
        flags = 0
        target_key = key_norm
        
        # Check command modifier shortcuts
        if key_norm.startswith("cmd+") or key_norm.startswith("command+"):
            flags = Quartz.kCGEventFlagMaskCommand
            target_key = key_norm.split("+", 1)[1]
        
        # Keycode mapping table
        KEY_CODES = {
            "enter": 36,
            "return": 36,
            "tab": 48,
            "escape": 53,
            "space": 49,
            "arrowup": 126,
            "arrowdown": 125,
            "arrowleft": 123,
            "arrowright": 124,
            "a": 0,
            "c": 8,
            "l": 37,
            "r": 15,
            "t": 17,
            "v": 9,
            "w": 13,
        }
        
        if target_key not in KEY_CODES:
            return {"success": False, "error": f"Unsupported or unrecognized key '{target_key}' in shortcut '{key}'."}
            
        keycode = KEY_CODES[target_key]
        
        try:
            # 1. Key Down Event
            event_down = Quartz.CGEventCreateKeyboardEvent(None, keycode, True)
            if flags:
                Quartz.CGEventSetFlags(event_down, flags)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event_down)
            
            # 2. Key Up Event
            event_up = Quartz.CGEventCreateKeyboardEvent(None, keycode, False)
            if flags:
                Quartz.CGEventSetFlags(event_up, flags)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event_up)
            
            return {
                "success": True,
                "key": key,
                "message": f"Successfully simulated key press event for '{key}'."
            }
        except Exception as e:
            return {"success": False, "error": f"Failed to send keyboard event: {str(e)}"}
