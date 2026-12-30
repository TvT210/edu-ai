"""本地参考模型服务（OpenAI 兼容协议）。

为什么需要它：真实厂商接口要花钱、要密钥，常常还没有；
但"真实 HTTP 调用"这条链路（连接、鉴权头、json_schema 传参、流式 SSE、超时与错误处理）
必须先验证一遍，否则等接上真接口才发现问题。
本服务按 OpenAI 兼容协议实现 `POST /v1/chat/completions`：
- 带 `response_format.json_schema` 时按 schema 生成**合法 JSON**（能过 Pydantic 结构校验）；
- 带 `stream=true` 时按 SSE 分块返回；
- 不做推理，只按协议回显/拼装。

用法（用后端虚拟环境跑，fastapi 装在那里）：
    backend\\.venv\\Scripts\\python.exe tools/local_model_server.py --port 8020

config.yaml 里这样配（不绑定任何厂商，地址与密钥都自己填）：
    default_provider: local-http
    providers:
      - name: local-http
        protocol: openai_compatible
        base_url: http://127.0.0.1:8020/v1
        model: local-reference
        api_key: null
        enabled: true
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# edagent 放在 backend/app/packages；它的包初始化会用到 app.core.config，故两条路径都加
sys.path.insert(0, str(ROOT / "backend" / "app" / "packages"))
sys.path.insert(0, str(ROOT / "backend"))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse  # noqa: E402

from edagent.llm.mock import mock_value  # noqa: E402

app = FastAPI(title="本地参考模型服务（OpenAI 兼容）")


@app.get("/health")
async def health():
    return {"status": "up", "service": "local-reference-model"}


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    messages = body.get("messages") or []
    prompt = str(messages[-1]["content"]) if messages else ""

    schema = None
    response_format = body.get("response_format") or {}
    if response_format.get("type") == "json_schema":
        schema = (response_format.get("json_schema") or {}).get("schema")

    if schema:
        content = json.dumps(mock_value(schema), ensure_ascii=False)
    else:
        content = f"[local-reference] {prompt[:200]}"

    if body.get("stream"):
        async def sse():
            for i in range(0, len(content), 32):
                chunk = {"choices": [{"delta": {"content": content[i : i + 32]}}]}
                yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(sse(), media_type="text/event-stream")

    return JSONResponse(
        {
            "id": "local-ref-1",
            "object": "chat.completion",
            "model": body.get("model", "local-reference"),
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": len(prompt) // 2,
                "completion_tokens": len(content) // 2,
                "total_tokens": (len(prompt) + len(content)) // 2,
            },
        }
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8020)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    import uvicorn

    print(f"本地参考模型服务：http://{args.host}:{args.port}/v1（OpenAI 兼容协议）")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
