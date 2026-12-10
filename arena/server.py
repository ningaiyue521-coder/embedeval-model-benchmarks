from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import io
from pathlib import Path
import re
import secrets
import threading
import zipfile
from urllib.parse import urlsplit

from .core import Arena, ArenaError, CONTEXTS, VERSION

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8")}


def agent_document(arena, token, base):
    info = arena.agent_info(token)
    context = CONTEXTS[info["contextPolicy"]]
    return f"""# EmbedEval 自动评测入口

用户把这个链接交给你，是邀请你作为评测协调者完成本轮题目。
本轮编号：{info['id']}。题目总数：{info['total']}。模式：{context}。
规则：固定上游 L0/L3 静态规则；不编译、不运行候选代码；只计每题首次答案。
不要把静态规则分描述为实机修复率。模型名称、档位和会话隔离情况由你如实声明。

## 如何自动执行

1. 先用 `GET {base}/api/agent/info` 读取状态，不要重新创建轮次。
2. 用 register 登记当前实际使用的模型、提供方和思考档位，随后不能更改。
3. claim 领取一道题，先保存领取编号和原始题面。
4. 若模式为 fresh：为这道题建立全新的独立模型会话/子代理，只发送返回的
   candidateInstructions 与 prompt。该答题会话禁止文件、工具、搜索、参考答案和判题反馈。
   协调者只分发、收集和提交，不代替答题会话思考。不要将前一题答案带入下一题。
   若你不能创建独立上下文，请停止并告诉用户，需要改用另一个 shared 模式轮次。
5. 将该会话的首次完整最终回答原样 submit。空回答、拒答和格式错误也必须记录，不能重答。
6. 继续领取，直到 remaining=0 且 inflight=0。不要读取管理面板、历史答卷或逐题评分来调整答案。
   若用户暂停，停止领取；结束时报告本轮进度链接和最终总分。
7. 请求超时可以重传同一份答案；不同内容会被拒绝。已经领取的题永不自动重置。
   若原答题会话丢失且无法找回首次答案，用 fail 记录中断，不得另开会话重答。
   配额、网络或会话丢失等基础设施异常单独记录，该轮不产生正式排名；不要当作模型规则检查失败。

本入口支持有 HTTP/终端工具的大模型助手。没有工具执行能力的聊天页面不能仅靠打开链接自动跑题。
使用的是你所在平台本身的模型额度；评分服务不提供模型，也不需要你的 API Key。

## HTTP 接口

所有 /api/agent/* 请求都需要：
Authorization: Bearer {token}
Content-Type: application/json（POST 时）

- GET {base}/api/agent/info
- POST {base}/api/agent/register
  {{"model":"实际模型名称","provider":"平台名称","effort":"实际档位"}}
- POST {base}/api/agent/claim
  {{"workerId":"协调者执行槽标识","contextId":"本题全新会话的唯一标识"}}
- POST {base}/api/agent/submit
  {{"claimId":"领取返回值","answer":"首次原始完整回答"}}
  可选 usage={{"inputTokens":0,"cachedInputTokens":0,"outputTokens":0,"thinkingTokens":0}}、seconds。
- POST {base}/api/agent/fail
  {{"claimId":"领取返回值","reason":"如实记录无法完成的原因"}}

提交接口只返回保存确认，不返回逐题分数或判题细节。全部完成后 info 才返回最终分数。
成绩与进度（供用户查看）：{base}/#run={info['id']}

## 可下载的工具

无需第三方依赖的 Python 客户端：{base}/downloads/agent_client.py
下载后执行 `python agent_client.py --help` 查看登记、领题、交卷和查看进度命令。
支持 MCP 的助手也可使用分发包里的 `arena.mcp` 标准输入输出桥接器。
"""


def make_server(directory, port=8770, host="127.0.0.1", public_url=None, arena=None, agent_binary=None):
    store = arena or Arena(directory)
    canonical = public_url.rstrip("/") if public_url else None
    if canonical:
        parsed = urlsplit(canonical)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.username or parsed.path:
            raise ValueError("--public-url 必须是 http(s) 的网站根地址")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            # Invite and management tokens must not appear in URL logs.
            pass

        def base(self):
            return canonical or f"http://127.0.0.1:{self.server.server_port}"

        def send(self, status, value, kind="application/json; charset=utf-8", download=None):
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False).encode("utf-8")
            elif isinstance(value, str):
                value = value.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(value)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            if download:
                self.send_header("Content-Disposition", f'attachment; filename="{download}"')
            self.end_headers()
            self.wfile.write(value)

        def check_host(self):
            allowed = {urlsplit(self.base()).netloc.lower(), f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            if self.headers.get("Host", "").lower() not in allowed:
                raise ArenaError("Host 不匹配", 403)

        def owner(self):
            return secrets.compare_digest(self.headers.get("X-Owner-Token", "").encode("utf-8"), store.owner_key.encode("utf-8"))

        def require_owner(self):
            if not self.owner():
                raise ArenaError("需要管理入口；参测链接不能访问答卷和评分细节", 403)

        def token(self):
            text = self.headers.get("Authorization", "")
            if not text.startswith("Bearer ") or len(text) > 200:
                raise ArenaError("缺少评测入口凭据", 401)
            return text[7:]

        def run_id(self, path, suffix=""):
            match = re.fullmatch(r"/api/owner/runs/([a-f0-9]{16})" + re.escape(suffix), path)
            return match.group(1) if match else None

        def do_GET(self):
            try:
                self.check_host()
                path = urlsplit(self.path).path
                if path in ASSETS:
                    name, kind = ASSETS[path]
                    return self.send(200, (WEB / name).read_bytes(), kind)
                if path == "/favicon.ico":
                    return self.send(204, b"", "image/x-icon")
                if path == "/api/health":
                    return self.send(200, {"app": "embedeval-arena", "version": VERSION, "cases": len(store.cases), "scope": store.manifest["scope"]})
                if path == "/api/overview":
                    value = store.overview()
                    value["owner"] = self.owner()
                    return self.send(200, value)
                if path == "/api/agent/info":
                    return self.send(200, store.agent_info(self.token()))
                if re.fullmatch(r"/agent/[A-Za-z0-9_-]{30,100}", path):
                    return self.send(200, agent_document(store, path.split("/")[-1], self.base()), "text/markdown; charset=utf-8")
                if path == "/downloads/agent_client.py":
                    return self.send(200, (Path(__file__).parent / "agent_client.py").read_bytes(), "text/x-python; charset=utf-8", "agent_client.py")
                if path == "/downloads/EmbedEval-Agent.exe" and agent_binary and Path(agent_binary).is_file():
                    return self.send(200, Path(agent_binary).read_bytes(), "application/octet-stream", "EmbedEval-Agent.exe")
                if path == "/api/owner/export":
                    raise ArenaError("请在具体轮次中导出", 400)
                run_id = self.run_id(path)
                if run_id:
                    self.require_owner()
                    value = store.get(run_id, owner=True)
                    value["inviteUrl"] = self.base() + "/agent/" + value.pop("token")
                    return self.send(200, value)
                run_id = self.run_id(path, "/report")
                if run_id:
                    self.require_owner()
                    return self.send(200, store.export(run_id), download=f"embedeval-{run_id}.json")
                run_id = self.run_id(path, "/participant.zip")
                if run_id:
                    self.require_owner()
                    run = store.get(run_id, owner=True)
                    invite = self.base() + "/agent/" + run["token"]
                    output = io.BytesIO()
                    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as package:
                        package.writestr("START_HERE.md", agent_document(store, run["token"], self.base()))
                        package.writestr("invitation.txt", invite + "\n")
                        package.write(Path(__file__).parent / "agent_client.py", "agent_client.py")
                        if agent_binary and Path(agent_binary).is_file():
                            package.write(agent_binary, "EmbedEval-Agent.exe")
                    return self.send(200, output.getvalue(), "application/zip", f"EmbedEval-Participant-{run_id}.zip")
                match = re.fullmatch(r"/api/owner/runs/([a-f0-9]{16})/answers/(\d+)", path)
                if match:
                    self.require_owner()
                    return self.send(200, store.answer(match.group(1), int(match.group(2))))
                raise ArenaError("没有这个页面", 404)
            except ArenaError as exc:
                self.send(exc.status, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                self.send(500, {"error": "服务处理失败，请在本机检查运行环境"})

        def do_POST(self):
            try:
                self.check_host()
                origin = self.headers.get("Origin")
                allowed_origins = {self.base(), f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}
                if origin and origin not in allowed_origins:
                    raise ArenaError("不接受其他网站发起的操作", 403)
                if not self.headers.get("Content-Type", "").startswith("application/json"):
                    raise ArenaError("需要 JSON 请求", 415)
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    raise ArenaError("请求长度不合法")
                if not 0 < length <= 1_500_000:
                    self.close_connection = True
                    raise ArenaError("请求超过大小限制", 413)
                try:
                    data = json.loads(self.rfile.read(length))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise ArenaError("JSON 格式不合法")
                if not isinstance(data, dict):
                    raise ArenaError("JSON 必须是对象")
                path = urlsplit(self.path).path
                if path == "/api/owner/runs":
                    self.require_owner()
                    result = store.create(data.get("title", ""), data.get("preset", "full"), data.get("contextPolicy", "fresh"), data.get("maxInflight", 4))
                    result["inviteUrl"] = self.base() + "/agent/" + result.pop("token")
                    return self.send(201, result)
                run_id = self.run_id(path, "/control")
                if run_id:
                    self.require_owner()
                    result = store.control(run_id, data.get("action"))
                    result.pop("token", None)
                    return self.send(200, result)
                run_id = self.run_id(path, "/regrade")
                if run_id:
                    self.require_owner()
                    return self.send(200, store.regrade_errors(run_id))
                if path.startswith("/api/agent/"):
                    token = self.token()
                    if path == "/api/agent/register":
                        return self.send(200, store.register(token, data.get("model"), data.get("provider", ""), data.get("effort", "")))
                    if path == "/api/agent/claim":
                        return self.send(200, store.claim(token, data.get("workerId"), data.get("contextId")))
                    if path == "/api/agent/submit":
                        return self.send(200, store.submit(token, data.get("claimId"), data.get("answer"), data.get("usage"), data.get("seconds")))
                    if path == "/api/agent/fail":
                        return self.send(200, store.fail(token, data.get("claimId"), data.get("reason")))
                raise ArenaError("没有这个接口", 404)
            except ArenaError as exc:
                self.send(exc.status, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                self.send(500, {"error": "服务处理失败，原始首答不会因此被解锁"})

    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    httpd.arena = store
    httpd.base_url = canonical or f"http://127.0.0.1:{httpd.server_port}"
    return httpd
