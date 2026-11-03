"""
PC Agent for Kally.
Specialist agent responsible for Windows OS automation, hardware monitoring,
application lifecycle, and file organization with strict security guards.
"""

from typing import Dict, Any, Optional
from integrations.windows.system_controller import WindowsSystemController
from security.approvals import ApprovalGate
from security.policy import SecurityPolicy
from security.audit import AuditLogger
from core.event_bus import bus

audit = AuditLogger()


class PCAgent:
    def __init__(self):
        self.controller = WindowsSystemController()

    def execute_directive(self, action: str, parameters: Dict[str, Any] = None, user_confirmed: bool = False) -> Dict[str, Any]:
        """Executes a Windows automation task with security enforcement."""
        params = parameters or {}
        action_clean = action.upper().strip()

        # 1. Hardware Telemetry & GPU NVML
        if action_clean in ("GET_TELEMETRY", "SYSTEM_STATUS", "HARDWARE_HEALTH", "GPU_STATUS"):
            data = self.controller.get_hardware_telemetry()
            bus.publish("telemetry_update", data)
            audit.log("PC_ACTION", "PCAgent", "GET_TELEMETRY", "system", "SUCCESS")
            return {"status": "success", "data": data}

        # 2. Launch Application
        if action_clean in ("LAUNCH_APP", "OPEN_APP"):
            app_name = params.get("app_name", "").strip()
            if not SecurityPolicy.is_app_approved(app_name):
                return {
                    "status": "blocked",
                    "reason": f"Application '{app_name}' is not in the approved application allowlist."
                }
            result = self.controller.launch_application(app_name)
            audit.log("PC_ACTION", "PCAgent", "LAUNCH_APP", app_name, "SUCCESS")
            return {"status": "success", "result": result}

        # 3. Close Application (Guarded Action)
        if action_clean in ("CLOSE_APP", "TERMINATE_APP"):
            app_name = params.get("app_name", "").strip()
            res = ApprovalGate.execute_guarded(
                action_type="CLOSE_APP",
                target=app_name,
                execution_func=lambda: self.controller.close_application(app_name),
                user_confirmed=user_confirmed,
                actor="PCAgent"
            )
            return {"status": "blocked" if res.get("blocked") else "success", **res}

        # 4. List Running Processes
        if action_clean in ("LIST_PROCESSES", "LIST_APPS"):
            procs = self.controller.list_running_processes(limit=params.get("limit", 15))
            audit.log("PC_ACTION", "PCAgent", "LIST_PROCESSES", "system", "SUCCESS")
            return {"status": "success", "processes": procs}

        # 5. Search Files (Drive D:)
        if action_clean in ("SEARCH_FILES", "FIND_FILES"):
            query = params.get("query", "")
            root = params.get("root_dir", "D:\\CHERRY")
            matches = self.controller.search_files(query=query, root_dir=root, limit=params.get("limit", 10))
            audit.log("PC_ACTION", "PCAgent", "SEARCH_FILES", query, "SUCCESS")
            return {"status": "success", "matches": matches}

        # 6. Organize Downloads / Folder
        if action_clean in ("ORGANIZE_FOLDER", "ORGANIZE_DOWNLOADS"):
            target_folder = params.get("folder_path", "C:\\Users\\USER\\Downloads")
            res = ApprovalGate.execute_guarded(
                action_type="ORGANIZE_FOLDER",
                target=target_folder,
                execution_func=lambda: self.controller.organize_directory(target_folder),
                user_confirmed=user_confirmed,
                actor="PCAgent"
            )
            return {"status": "blocked" if res.get("blocked") else "success", **res}

        # 7. Take Screenshot
        if action_clean in ("TAKE_SCREENSHOT", "CAPTURE_SCREEN"):
            result = self.controller.capture_screenshot()
            audit.log("PC_ACTION", "PCAgent", "TAKE_SCREENSHOT", "screen", "SUCCESS")
            return {"status": "success", "result": result}

        # 8. Lock Workstation (Guarded Action)
        if action_clean in ("LOCK_WORKSTATION", "LOCK_PC"):
            res = ApprovalGate.execute_guarded(
                action_type="LOCK_WORKSTATION",
                target="workstation",
                execution_func=lambda: self.controller.lock_workstation(),
                user_confirmed=user_confirmed,
                actor="PCAgent"
            )
            return {"status": "blocked" if res.get("blocked") else "success", **res}

        return {"status": "error", "reason": f"Unknown directive: '{action}'"}
