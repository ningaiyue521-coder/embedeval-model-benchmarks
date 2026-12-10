from pathlib import Path
import argparse
import json
import sys


def main():
    parser = argparse.ArgumentParser(description="EmbedEval 嵌入式模型评测台")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="启动进度面板、模型邀请接口和本地判题服务")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8770)
    serve.add_argument("--public-url", help="公网部署时填写 HTTPS 网站根地址")
    default_agent = Path(sys.executable).with_name("EmbedEval-Agent.exe") if getattr(sys, "frozen", False) else Path(__file__).parent / "dist" / "windows" / "EmbedEval-Agent.exe"
    serve.add_argument("--agent-client", default=str(default_agent), help="可选的独立Windows参测客户端路径")
    default_data = Path(sys.executable).parent / "EmbedEval-data" if getattr(sys, "frozen", False) else Path(__file__).parent / "var"
    serve.add_argument("--data", default=str(default_data))
    sub.add_parser("doctor", help="仅检查冻结题库、依赖和本地评分环境，不调用模型")
    sub.add_parser("mcp", help="MCP stdio 桥接器；后接 --invite 邀请链接")
    if len(sys.argv) > 1 and sys.argv[1] == "mcp":
        from .mcp import main as mcp_main
        return mcp_main(sys.argv[2:])
    args = parser.parse_args()
    if args.command == "doctor":
        import bench
        manifest = bench.catalog()
        print(json.dumps({"cases": len(manifest["cases"]), "revision": manifest["revision"],
                          "upstreamPresent": bench.UPSTREAM.is_dir(), "scope": bench.SCOPE, "modelCalls": 0}, ensure_ascii=False, indent=2))
        return
    from .server import make_server
    httpd = make_server(args.data, args.port, args.host, args.public_url, agent_binary=args.agent_client)
    info = {"dashboard": httpd.base_url, "ownerDashboard": httpd.base_url + "/#owner=" + httpd.arena.owner_key,
            "dataDirectory": str(httpd.arena.directory), "pid": __import__("os").getpid(),
            "modelCalls": 0, "listenHost": args.host, "port": httpd.server_port}
    (httpd.arena.directory / "launch.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
