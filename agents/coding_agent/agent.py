"""
Coding Agent for Kally.
Handles code generation, syntax validation, script explanations,
and isolated execution within a quarantined sandbox strictly on Drive D.
Enforces security approval gates for any script execution.
"""

import ast
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from kally.config import Config
from security.approvals import ApprovalGate
from security.policy import SecurityPolicy, RiskLevel


class CodingAgent:
    def __init__(self, sandbox_dir: Optional[Path] = None):
        self.name = "CodingAgent"
        self.sandbox_dir = sandbox_dir or Config.SANDBOX_DIR
        self.sandbox_dir.mkdir(parents=True, exist_ok=True)

    def analyze_python_syntax(self, code: str) -> Dict[str, Any]:
        """Validates Python syntax using the AST parser."""
        try:
            tree = ast.parse(code)
            functions = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
            classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
            imports = []
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    for alias in n.names:
                        imports.append(alias.name)
                elif isinstance(n, ast.ImportFrom):
                    imports.append(n.module or "")

            return {
                "valid": True,
                "message": "Syntax is completely valid.",
                "functions": functions,
                "classes": classes,
                "imports": list(set(imports))
            }
        except SyntaxError as e:
            return {
                "valid": False,
                "message": f"SyntaxError at line {e.lineno}: {e.msg}",
                "line": e.lineno,
                "offset": e.offset
            }

    def _inspect_safety(self, code: str) -> Dict[str, Any]:
        """Scans code for dangerous patterns or prohibited disk escapes."""
        lower = code.lower()
        forbidden_patterns = [
            "format c:", "rmdir /s /q c:", "del /f /s /q c:",
            "shutil.rmtree('c:", 'shutil.rmtree("c:',
            ":(){ :|:& };:", "drop database", "sudo rm"
        ]
        for p in forbidden_patterns:
            if p in lower:
                return {
                    "safe": False,
                    "reason": f"Potentially destructive command pattern detected: '{p}'."
                }
        return {"safe": True, "reason": "No destructive patterns identified."}

    def write_script_to_sandbox(self, filename: str, code: str) -> Dict[str, Any]:
        """Writes a script strictly into the quarantined sandbox directory on Drive D."""
        # Sanitize filename to avoid path traversal
        clean_name = Path(filename).name
        target_path = self.sandbox_dir / clean_name

        safety = self._inspect_safety(code)
        if not safety["safe"]:
            return {
                "status": "blocked",
                "reason": safety["reason"]
            }

        target_path.write_text(code, encoding="utf-8")
        return {
            "status": "success",
            "filename": clean_name,
            "path": str(target_path),
            "size_bytes": len(code.encode("utf-8"))
        }

    def execute_script(self, filename: str, language: str = "python", timeout_sec: int = 10, user_confirmed: bool = False) -> Dict[str, Any]:
        """Runs script inside the Drive D sandbox with SecurityGate check."""
        clean_name = Path(filename).name
        script_path = self.sandbox_dir / clean_name

        if not script_path.exists():
            return {
                "status": "error",
                "message": f"Script '{clean_name}' does not exist in sandbox directory ({self.sandbox_dir})."
            }

        def run_script():
            if language.lower() in ("python", "py"):
                cmd = [sys.executable, str(script_path)]
            elif language.lower() in ("powershell", "ps1"):
                cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)]
            else:
                raise ValueError(f"Unsupported language '{language}'")

            res = subprocess.run(
                cmd,
                cwd=str(self.sandbox_dir),
                capture_output=True,
                text=True,
                timeout=timeout_sec
            )
            return {
                "exit_code": res.returncode,
                "stdout": res.stdout.strip(),
                "stderr": res.stderr.strip()
            }

        guarded = ApprovalGate.execute_guarded(
            action_type="EXECUTE_SCRIPT",
            target=str(script_path),
            execution_func=run_script,
            user_confirmed=user_confirmed,
            actor="CodingAgent"
        )

        if guarded.get("blocked"):
            return {
                "status": "blocked",
                "reason": guarded.get("reason", "Action requires confirmation.")
            }

        res_data = guarded.get("result", {})
        return {
            "status": "success",
            "exit_code": res_data.get("exit_code", 0),
            "stdout": res_data.get("stdout", ""),
            "stderr": res_data.get("stderr", "")
        }

    def execute_directive(self, directive: str, params: Dict[str, Any] = None, user_confirmed: bool = False) -> Dict[str, Any]:
        """Standard Kally agent directive executor."""
        params = params or {}
        d = directive.upper()

        if d == "ANALYZE_CODE":
            code = params.get("code", "")
            return self.analyze_python_syntax(code)

        elif d == "WRITE_SCRIPT":
            filename = params.get("filename", "script.py")
            code = params.get("code", "")
            return self.write_script_to_sandbox(filename, code)

        elif d == "EXECUTE_SCRIPT":
            filename = params.get("filename", "")
            language = params.get("language", "python")
            timeout_sec = int(params.get("timeout_sec", 10))
            return self.execute_script(filename, language=language, timeout_sec=timeout_sec, user_confirmed=user_confirmed)

        return {
            "status": "error",
            "message": f"Unknown directive '{directive}' for CodingAgent."
        }
