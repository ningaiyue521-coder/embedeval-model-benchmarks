"""Standalone, standard-library-only client for an EmbedEval invitation.

This client moves questions and first answers; it does not supply an LLM or an API key.
"""
import argparse
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, ProxyHandler, build_opener


class Client:
    def __init__(self, invitation):
        parsed = urlsplit(invitation.strip())
        match = re.fullmatch(r"/agent/([A-Za-z0-9_-]{30,100})/?", parsed.path)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.username or not match:
            raise ValueError("需要完整的 http(s)://主机/agent/评测凭据 邀请链接")
        self.base = parsed.scheme + "://" + parsed.netloc
        self.token = match.group(1)
        self.opener = build_opener(ProxyHandler({})) if parsed.hostname in ("127.0.0.1", "localhost", "::1") else build_opener()

    def call(self, operation="info", data=None):
        request = Request(self.base + "/api/agent/" + operation,
                          None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8"),
                          {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=120) as response:
                return json.loads(response.read())
        except HTTPError as exc:
            try:
                message = json.loads(exc.read()).get("error", "请求失败")
            except Exception:
                message = "HTTP " + str(exc.code)
            raise RuntimeError(message) from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--invite", required=True, help="管理者发来的 /agent/ 邀请链接")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="读取进度与尚未交卷的领取记录")
    register = commands.add_parser("register", help="锁定实际模型、平台和档位")
    register.add_argument("--model", required=True)
    register.add_argument("--provider", default="")
    register.add_argument("--effort", default="")
    claim = commands.add_parser("next", help="原子领取一道题；重复同一worker/context只返回原题")
    claim.add_argument("--worker", required=True)
    claim.add_argument("--context", required=True, help="本题全新独立上下文的唯一标识")
    claim.add_argument("--out", help="可选：将题面JSON保存到文件")
    submit = commands.add_parser("submit", help="提交已保存的首次原始答案；不重新生成")
    submit.add_argument("--claim", required=True)
    submit.add_argument("--answer-file", required=True)
    failure = commands.add_parser("fail", help="记录题目中断，锁定本题不重答")
    failure.add_argument("--claim", required=True)
    failure.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    client = Client(args.invite)
    if args.command == "register":
        result = client.call("register", {"model": args.model, "provider": args.provider, "effort": args.effort})
    elif args.command == "next":
        result = client.call("claim", {"workerId": args.worker, "contextId": args.context})
        if args.out:
            Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    elif args.command == "submit":
        result = client.call("submit", {"claimId": args.claim, "answer": Path(args.answer_file).read_text(encoding="utf-8-sig")})
    elif args.command == "fail":
        result = client.call("fail", {"claimId": args.claim, "reason": args.reason})
    else:
        result = client.call()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
