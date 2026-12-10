# EmbedEval Arena · 嵌入式模型评测台

将冻结的 614 道嵌入式 Bugfix 变体接入一个可恢复的评测流程：创建邀请 → 助手登记模型 → 逐题领取 → 保存首次原始答案 → 固定规则判分 → 实时进度与分组排名。

不需要把各平台 API Key 交给本程序。作答使用参测助手自身的模型额度；本程序只发题、收卷和评分。程序不会因为打开页面或创建邀请而自动调用模型。

## Windows 免安装包

1. 解压 Windows 包，运行 `EmbedEval-Server.exe`，或运行 `启动评测台.cmd`。
2. 程序会输出管理链接，也会写入同目录 `EmbedEval-data/launch.json` 的 `ownerDashboard`。
3. 打开管理链接，为每个模型和思考档位分别创建“完整614题”入口。也可先做独立的10题预检，不与614题混排。
4. 点击“复制邀请”，把整段邀请发给本机 Codex、反重力或其他有工具能力的助手。也可点击“下载参测包”，把只包含本轮邀请、接入说明与客户端的 ZIP 交给助手。
5. 助手自行登记模型和档位，协调新的独立答题会话、领题和交卷。页面自动更新；做完后进入对应榜单。

**给模型的是邀请链接或 `EmbedEval-Agent.exe`，不要把整个服务端包、数据目录、管理链接或 `owner.key` 发给参测模型。** 客户端不含题库、参考代码或判题器。管理入口可以查看逐题答卷；邀请凭据只允许操作对应的一轮。

**本机链接的范围：** `127.0.0.1` 只对运行服务的同一台电脑有效。远端或云端助手需要一个能访问的公网 HTTPS 评分服务，不能直接访问你电脑的本机地址。本版本默认不开放到局域网或公网，不改变 VPN、系统代理、防火墙或开机启动。

服务端关闭时停止接收答卷；重新启动会保留已领题和首答。关掉浏览器不影响服务；答题助手仍需要持续运行。

## 参测助手怎么接入

邀请页是一份模型可读的完整操作协议。助手可直接调用 HTTP 接口，也可下载纯标准库 Python 客户端（Python 3.8+）：

```text
http://评分服务/downloads/agent_client.py
```

Windows 客户端命令：

```powershell
.\EmbedEval-Agent.exe --invite "完整邀请链接" info
.\EmbedEval-Agent.exe --invite "完整邀请链接" register --model "实际模型" --provider "实际平台" --effort "实际档位"
.\EmbedEval-Agent.exe --invite "完整邀请链接" next --worker "slot-1" --context "本题新的独立会话标识" --out task.json
.\EmbedEval-Agent.exe --invite "完整邀请链接" submit --claim "task.json里的claimId" --answer-file first-answer.txt
```

Python 客户端使用相同参数：`python agent_client.py --invite "…" info`。客户端不会自己调用任何模型；它是协调助手收发题目与首答的工具。

每题的全新答题会话只拿 `candidateInstructions` 和 `prompt`，不拿接入凭据、历史答案或逐题评分。协调者负责循环调度，不能在同一聊天中回答完所有题后声称“独立上下文”。无法创建独立会话的助手应明确停止，或由管理者另建 shared 模式轮次。

### MCP 接入

桥接器支持 MCP stdio `2025-11-25` 兼容协议，提供五个工具：

- `exam_info`：进度和未交卷的领取记录。
- `exam_register`：锁定模型、平台与思考档位。
- `exam_next`：领取一题。
- `exam_submit`：锁定首次完整原始答案。
- `exam_fail`：记录原会话中断，不换会话重答。

在支持 MCP 的模型助手中配置（路径与邀请链接替换为实际值）：

```json
{
  "mcpServers": {
    "embedeval-exam": {
      "command": "D:/EmbedEval/EmbedEval-Agent.exe",
      "args": ["mcp", "--invite", "https://评分服务/agent/本轮凭据"]
    }
  }
}
```

源码方式：`python -m arena mcp --invite "邀请链接"`。本工具不会替你修改 Codex 或反重力的全局 MCP 配置。

## 首答、评分和排名规则

- 保持上游提交 `fdbcb9b93476149cce2d395532bf5164811fe053` 的614个题面与 L0/L3 判题函数。
- 领题时先原子登记唯一尝试。重复同一执行槽和会话的领题请求返回同一题，不另开尝试。
- **先持久化原始首次回答，再提取代码和评分。** 空答、拒答、多个代码块等格式错误也锁定；不能提交一份修改后的答案刷分。
- 网络重传可重复提交完全相同的答案，不增加题数。不同答案一律拒绝覆盖。
- 重启只会对已保存但未评分的同一份答卷继续本地判分，不重发已领题、不重新调用模型。
- 原会话丢失且首次答案无法找回时，记录 `fail`，作为基础设施异常单独保留，该轮不进入正式排名；不能重答或静默跳过以抬高分数。拒答应提交模型的原始拒答文本，不应伪装成传输错误。
- 判题器异常保留原答卷，标为基础设施错误，该轮不进入排名。恢复环境后，管理者可仅重试本地判分，使用的仍是同一份首答，不调用模型。
- 规则分 = 通过题数 ÷ 本轮总题数 × 100。部分完成显示暂计分，不按已答题数缩小分母。
- 只有全部题目处理完且无判题异常的轮次进入排名。同题面、规则、接入协议和上下文模式才在同一榜单比较。
- 模型身份、档位、会话隔离和可选 token 用量为助手声明，不能当作服务商内部行为的独立认证。
- 不将旧 CLI 实测结果自动混入新协议的榜单，不重跑或覆盖旧答卷。

这里只运行静态规则检查，**没有编译、仿真或实板验证，不等同于真实修复率**。上游存在已知文本规则误判，见原仓库 `docs/grader-limitations.md`。不执行提交的 C 代码，也不使用判题大模型。

## 从源码启动

服务器需要 Python 3.12+。从 GitHub 克隆仓库后，还需执行 `python setup_upstream.py` 获取冻结版本判题器；Release 的源码运行包已包含评分文件，可跳过此步：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m arena doctor
.\.venv\Scripts\python.exe -m arena serve --port 8770
```

在原开发仓库内可复用已有 `.venv` 和 `.upstream`。源码分发包已包含评分所需的冻结元数据、检查器与上游 Python 源文件，不含上游参考答案、历史答卷或本机账号数据。

## 部署为公网链接

源码包可放到自己的 Python 3.12 服务器；将数据目录挂载到持久磁盘，在 HTTPS 反向代理后运行：

```bash
python -m arena serve --host 0.0.0.0 --port 8770 --data /data/embedeval --public-url https://exam.example.com
```

包内 `Dockerfile` 可在源码分发根目录构建。需要把 `--public-url` 设置为实际域名并配置 HTTPS 代理。管理码与邀请均为访问凭据；公网部署只分享参测邀请，不公开管理链接或数据目录。部署使用你自己的服务器和域名。GitHub 提供代码与下载入口，公网评测服务需要另行部署。

## 验证与构建

开发仓库中运行（不调用模型）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest -v arena.test_arena test_bench
node --check arena/web/app.js
```

`arena/build_release.py` 使用独立构建环境中的 PyInstaller 6.22.3（中间文件写入被忽略的 `arena/build/`，成品写入 `arena/dist/`） 生成 Windows 服务端、精简参测客户端和源码包。打包采用文件白名单；不包含 `var/`、SQLite、管理码、订阅、模型账号凭据或历史答卷。

Apache-2.0。保留原项目与上游的 LICENSE / NOTICE。本工具不是 EmbedEval 官方榜单。
