"""MCP stdio bridge, legacy protocol 2025-11-25 (modern clients may fall back).

The bridge only has the capability of one invitation. It cannot create runs,
read reference answers or access the owner's grading API.
"""
import argparse
import json
import sys

from .agent_client import Client


def schema(properties=None, required=None):
    return {"type": "object", "properties": properties or {}, "required": required or [], "additionalProperties": False}


TEXT = {"type": "string"}
TOOLS = [
    {"name": "exam_info", "description": "读取本轮进度、模式、剩余题数和未交卷领取记录；未结束时无评分反馈。", "inputSchema": schema()},
    {"name": "exam_register", "description": "如实登记实际模型、平台和档位；登记后锁定，恢复时不能更换。", "inputSchema": schema({"model": TEXT, "provider": TEXT, "effort": TEXT}, ["model"])},
    {"name": "exam_next", "description": "领取一道题。fresh模式必须交给全新独立答题会话，只给题面和candidateInstructions，不给工具或反馈。每题仅一次。", "inputSchema": schema({"workerId": TEXT, "contextId": TEXT}, ["workerId", "contextId"])},
    {"name": "exam_submit", "description": "原样锁定首次完整最终答案。不能修改重交，不返回逐题评分细节。", "inputSchema": schema({"claimId": TEXT, "answer": TEXT}, ["claimId", "answer"])},
    {"name": "exam_fail", "description": "原会话丢失/拒答/失败时记录中断，消耗本题唯一尝试，不重置。", "inputSchema": schema({"claimId": TEXT, "reason": TEXT}, ["claimId", "reason"])},
]
OPERATIONS = {"exam_info": "info", "exam_register": "register", "exam_next": "claim", "exam_submit": "submit", "exam_fail": "fail"}


def dispatch(request, client):
    request_id = request.get("id")
    method = request.get("method")
    if request_id is None:
        return None
    if method == "initialize":
        value = {"protocolVersion": "2025-11-25", "capabilities": {"tools": {"listChanged": False}},
                 "serverInfo": {"name": "embedeval-exam", "version": "0.1.0"},
                 "instructions": "你是本轮的评测协调者。先exam_info，再登记，逐题创建独立答题上下文；只提交首次原始答案，不读取评分反馈。不能创建独立上下文时，告诉用户改建shared轮次。"}
    elif method == "ping":
        value = {}
    elif method == "tools/list":
        value = {"tools": TOOLS}
    elif method == "tools/call":
        params = request.get("params", {})
        name = params.get("name")
        if name not in OPERATIONS:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "Unknown exam tool"}}
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "Arguments must be an object"}}
        try:
            result = client.call(OPERATIONS[name], None if name == "exam_info" else arguments)
            value = {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}
        except Exception as exc:
            value = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found; this bridge supports MCP 2025-11-25"}}
    return {"jsonrpc": "2.0", "id": request_id, "result": value}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--invite", required=True)
    args = parser.parse_args(argv)
    client = Client(args.invite)
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            if len(line) > 1_500_000:
                raise ValueError("MCP message too large")
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("MCP message must be an object")
            response = dispatch(request, client)
        except Exception as exc:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        if response is not None:
            sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
