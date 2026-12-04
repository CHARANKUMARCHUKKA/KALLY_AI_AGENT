"""
Dynamic ReAct (Reasoning + Acting) Tool-Calling Engine for Kally.
Lets the LLM inspect tool schemas, choose tools dynamically, observe real
execution outputs, recover from errors, and stop safely on ApprovalGate blocks.
"""

import json
from typing import Dict, Any, List, Optional
from core.event_bus import bus
from kally.tools.registry import ToolRegistry


class ReActAgentLoop:
    def __init__(self, llm_client: Any, tool_registry: ToolRegistry, max_iterations: int = 6):
        self.llm = llm_client
        self.tools = tool_registry
        self.max_iterations = max_iterations

    def run(
        self,
        user_text: str,
        system_prompt: str = "",
        history: Optional[List[Dict[str, str]]] = None,
        user_confirmed: bool = False
    ) -> Dict[str, Any]:
        """
        Executes a dynamic multi-turn Thought -> Tool Call -> Observation loop.
        Returns early with status='PENDING_APPROVAL' if ApprovalGate blocks a critical tool.
        """
        if not self.llm or not hasattr(self.llm, "chat_with_tools"):
            return {"handled": False, "status": "UNAVAILABLE", "reason": "No tool-calling LLM configured."}

        messages: List[Dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            for item in history:
                messages.append({"role": item["role"], "content": item["content"]})
        messages.append({"role": "user", "content": user_text})

        tool_schemas = self.tools.get_openai_tools()
        trace: List[Dict[str, Any]] = []
        tools_used: List[str] = []

        for iteration in range(1, self.max_iterations + 1):
            llm_resp = self.llm.chat_with_tools(messages=messages, tools=tool_schemas)
            if not llm_resp:
                return {
                    "handled": False,
                    "status": "LLM_UNAVAILABLE",
                    "reason": "LLM endpoint did not respond.",
                    "trace": trace
                }

            assistant_text = llm_resp.get("content", "")
            tool_calls = llm_resp.get("tool_calls", [])

            # No tool calls -> LLM has reached a final natural-language answer
            if not tool_calls:
                return {
                    "handled": True,
                    "status": "COMPLETED",
                    "response": assistant_text,
                    "trace": trace,
                    "tools_used": list(dict.fromkeys(tools_used)),
                    "iterations": iteration
                }

            # Append assistant turn with requested tool calls
            raw_msg = llm_resp.get("raw_message") or {
                "role": "assistant",
                "content": assistant_text,
                "tool_calls": [
                    {"type": "function", "function": {"name": tc["name"], "arguments": tc["arguments"]}}
                    for tc in tool_calls
                ]
            }
            messages.append(raw_msg)

            # Execute each requested tool and feed real observations back to the LLM
            for tc in tool_calls:
                tool_name = tc.get("name", "")
                tool_args = tc.get("arguments", {}) or {}
                tools_used.append(tool_name)

                bus.publish("react_tool_call", {
                    "iteration": iteration,
                    "tool": tool_name,
                    "args": tool_args
                })

                obs = self.tools.execute(tool_name, tool_args, user_confirmed=user_confirmed)

                # Intercept ApprovalGate blocks immediately
                if isinstance(obs, dict) and obs.get("blocked"):
                    trace.append({
                        "iteration": iteration,
                        "thought": assistant_text or f"Calling {tool_name}",
                        "tool": tool_name,
                        "args": tool_args,
                        "observation": obs,
                        "blocked": True
                    })
                    return {
                        "handled": True,
                        "status": "PENDING_APPROVAL",
                        "blocked": True,
                        "response": obs.get("reason"),
                        "pending_action": {
                            "tool": tool_name,
                            "args": tool_args,
                            "approval_request": obs.get("approval_request")
                        },
                        "trace": trace,
                        "tools_used": list(dict.fromkeys(tools_used))
                    }

                obs_str = json.dumps(obs, default=str, ensure_ascii=False)
                trace.append({
                    "iteration": iteration,
                    "thought": assistant_text or f"Executing {tool_name}",
                    "tool": tool_name,
                    "args": tool_args,
                    "observation": obs
                })

                messages.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": obs_str
                })

        # Max iterations reached: summarize gracefully
        last_obs = trace[-1]["observation"] if trace else "No observations."
        return {
            "handled": True,
            "status": "MAX_ITERATIONS_REACHED",
            "response": f"Completed {len(trace)} reasoning steps. Latest observation: {json.dumps(last_obs, default=str)[:400]}",
            "trace": trace,
            "tools_used": list(dict.fromkeys(tools_used)),
            "iterations": self.max_iterations
        }
