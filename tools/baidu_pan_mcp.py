"""百度网盘连接器本地 SSE MCP 客户端（复用宿主提供的连接器凭据，不落盘 token）。

用法：
  py tools/baidu_pan_mcp.py list-tools
  py tools/baidu_pan_mcp.py call <tool_name> '{"arg": "value"}'
"""
from __future__ import annotations

import json
import os
import queue
import sys
import threading
from typing import Any

import httpx


class BaiduPanMCP:
    def __init__(self) -> None:
        cfg = json.loads(os.environ["CODEBUDDY_MCP_CONFIG"])
        server = cfg["mcpServers"]["baidu-netdisk"]
        self.url = server["url"]
        self.headers = dict(server["headers"])
        self.session_id: str | None = None
        self.messages: queue.Queue[dict[str, Any]] = queue.Queue()
        self._client = httpx.Client(timeout=120)
        self._start_sse()

    def _start_sse(self) -> None:
        def worker() -> None:
            try:
                with self._client.stream(
                    "GET", self.url, headers={**self.headers, "Accept": "text/event-stream"}
                ) as resp:
                    resp.raise_for_status()
                    event = ""
                    for line in resp.iter_lines():
                        if line.startswith("event:"):
                            event = line[6:].strip()
                        elif line.startswith("data:"):
                            data = line[5:].strip()
                            if event == "endpoint":
                                self.session_id = data
                                self.messages.put({"_endpoint": data})
                            elif data:
                                try:
                                    self.messages.put(json.loads(data))
                                except json.JSONDecodeError:
                                    pass
                            event = ""
                        elif not line:
                            event = ""
            except Exception as exc:  # noqa: BLE001
                self.messages.put({"_error": str(exc)})

        t = threading.Thread(target=worker, daemon=True)
        t.start()
        msg = self.messages.get(timeout=20)
        if "_error" in msg:
            raise RuntimeError(f"SSE connect failed: {msg['_error']}")
        self.endpoint = self._abs(msg["_endpoint"])
        self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "edu-ai-import", "version": "1.0"},
            },
        )
        self._notify("notifications/initialized", {})

    def _abs(self, path: str) -> str:
        if path.startswith("http"):
            return path
        from urllib.parse import urlparse

        parsed = urlparse(self.url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        return origin + (path if path.startswith("/") else "/" + path)

    def _notify(self, method: str, params: dict[str, Any]) -> None:
        self._client.post(
            self.endpoint,
            headers={**self.headers, "Content-Type": "application/json"},
            json={"jsonrpc": "2.0", "method": method, "params": params},
            timeout=30,
        )

    def _rpc(self, method: str, params: dict[str, Any], req_id: int = 1) -> Any:
        body = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        resp = self._client.post(
            self.endpoint,
            headers={**self.headers, "Content-Type": "application/json"},
            json=body,
            timeout=120,
        )
        resp.raise_for_status()
        while True:
            msg = self.messages.get(timeout=120)
            if "_error" in msg:
                raise RuntimeError(msg["_error"])
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(json.dumps(msg["error"], ensure_ascii=False))
                return msg.get("result")

    def list_tools(self) -> Any:
        return self._rpc("tools/list", {}, req_id=2)

    def call(self, name: str, args: dict[str, Any] | None = None, req_id: int = 3) -> Any:
        return self._rpc("tools/call", {"name": name, "arguments": args or {}}, req_id=req_id)


def main() -> None:
    mcp = BaiduPanMCP()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list-tools"
    if cmd == "list-tools":
        print(json.dumps(mcp.list_tools(), ensure_ascii=False, indent=2))
    elif cmd == "call":
        name = sys.argv[2]
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        print(json.dumps(mcp.call(name, args), ensure_ascii=False, indent=2))
    else:
        raise SystemExit(f"unknown command: {cmd}")


if __name__ == "__main__":
    main()
