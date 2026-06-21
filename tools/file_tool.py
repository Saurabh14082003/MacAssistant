import os
import shutil
from typing import Dict, Any

class FileTool:
    """
    A secure tool to execute file and directory operations within a specified directory workspace.
    Prevents path traversal attacks using relative path confinement checks.
    """
    def __init__(self, base_dir: str = "."):
        # Resolve base directory absolutely
        self.base_dir = os.path.abspath(base_dir)

    def _safe_path(self, path: str) -> str:
        # Prevent directory traversal attacks by resolving paths safely
        abs_path = os.path.abspath(os.path.join(self.base_dir, path))
        if not abs_path.startswith(self.base_dir):
            raise PermissionError(f"Access denied: path '{path}' is outside the workspace '{self.base_dir}'")
        return abs_path

    def create_folder(self, path: str) -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            if os.path.exists(target):
                if os.path.isdir(target):
                    return {"success": True, "message": f"Folder '{path}' already exists."}
                else:
                    return {"success": False, "error": f"Path '{path}' exists but is a file."}
            os.makedirs(target, exist_ok=True)
            return {"success": True, "message": f"Folder '{path}' created successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to create folder '{path}': {str(e)}"}

    def delete_folder(self, path: str) -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            if not os.path.exists(target):
                return {"success": False, "error": f"Folder '{path}' does not exist."}
            if not os.path.isdir(target):
                return {"success": False, "error": f"Path '{path}' exists but is not a folder."}
            shutil.rmtree(target)
            return {"success": True, "message": f"Folder '{path}' deleted successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to delete folder '{path}': {str(e)}"}

    def rename_folder(self, path: str, new_path: str) -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            dest = self._safe_path(new_path)
            if not os.path.exists(target):
                return {"success": False, "error": f"Source '{path}' does not exist."}
            if os.path.exists(dest):
                return {"success": False, "error": f"Destination '{new_path}' already exists."}
            os.rename(target, dest)
            return {"success": True, "message": f"Renamed '{path}' to '{new_path}' successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to rename '{path}' to '{new_path}': {str(e)}"}

    def create_file(self, path: str, content: str = "") -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            if os.path.exists(target):
                return {"success": False, "error": f"File '{path}' already exists."}
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as f:
                f.write(content)
            return {"success": True, "message": f"File '{path}' created successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to create file '{path}': {str(e)}"}

    def read_file(self, path: str) -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            if not os.path.exists(target):
                return {"success": False, "error": f"File '{path}' does not exist."}
            if not os.path.isfile(target):
                return {"success": False, "error": f"Path '{path}' exists but is not a file."}
            with open(target, "r", encoding="utf-8") as f:
                content = f.read()
            return {"success": True, "content": content, "message": f"File '{path}' read successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to read file '{path}': {str(e)}"}

    def write_file(self, path: str, content: str) -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as f:
                f.write(content)
            return {"success": True, "message": f"File '{path}' written successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to write to file '{path}': {str(e)}"}

    def delete_file(self, path: str) -> Dict[str, Any]:
        try:
            target = self._safe_path(path)
            if not os.path.exists(target):
                return {"success": False, "error": f"File '{path}' does not exist."}
            if not os.path.isfile(target):
                return {"success": False, "error": f"Path '{path}' exists but is not a file."}
            os.remove(target)
            return {"success": True, "message": f"File '{path}' deleted successfully."}
        except Exception as e:
            return {"success": False, "error": f"Failed to delete file '{path}': {str(e)}"}

    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if action == "create_folder":
                return self.create_folder(parameters["path"])
            elif action == "delete_folder":
                return self.delete_folder(parameters["path"])
            elif action == "rename_folder":
                return self.rename_folder(parameters["path"], parameters["new_path"])
            elif action == "create_file":
                content = parameters.get("content", "")
                return self.create_file(parameters["path"], content)
            elif action == "delete_file":
                return self.delete_file(parameters["path"])
            elif action == "read_file":
                return self.read_file(parameters["path"])
            elif action == "write_file":
                return self.write_file(parameters["path"], parameters["content"])
            else:
                return {"success": False, "error": f"Unknown action: '{action}'"}
        except KeyError as e:
            return {"success": False, "error": f"Missing required parameter: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"Unhandled error: {str(e)}"}

