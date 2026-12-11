# Windows 反重力更新后登不上：定位、备份、处理与回滚

案例验证日期：**2026-12-10**。文档整理日期：**2026-12-11**。

适用场景：浏览器中的 Google 授权已经成功，回到 Antigravity 后仍提示当前账号不符合使用条件，日志出现 `reason=ineligible` 或 `failure_kind=ineligible`；此前处理过的客户端在更新后再次出现同一问题。

本案例在 **Antigravity App 2.39.0 / Windows x64** 上定位到：更新替换了此前修改过的 `resources/bin/language_server.exe`，客户端再次按返回的 `ineligible` 字段拦住登录。原账号与同一可用美国出口下，原版未通过登录校验，准备好的修改副本和安装后的文件均连续三次返回有效登录态。

这里记录的是**非官方的客户端字段修改方法**：它会让客户端不再按原字段名读取该资格标志；它不等于 Google 服务端已经授予使用资格，也不改变账号地区、年龄状态、会员或额度。官方使用条件见 [Antigravity FAQ](https://antigravity.google/docs/faq/)。未知版本不要照搬二进制修改。

## 先区分是哪一种“登不上”

默认安装的日志目录：

```text
%APPDATA%\Antigravity\logs\main.log
%APPDATA%\Antigravity\logs\language_server.log
```

| 现象或日志 | 优先排查 | 本文的字段修改是否足以解决 |
|---|---|---|
| 浏览器授权完成，日志已有 `callback_received`、`code_exchanged`，随后 `ineligible` | 客户端读取的资格响应与账号/地区条件 | 仅本例的已知构建验证过登录校验恢复 |
| `reason=no_token`、`You are not logged into Antigravity` | 正常登录态或凭据缺失 | 需要先通过程序的官方登录流程 |
| `403 VALIDATION_REQUIRED`、`Verify your account to continue` | Google 本人或安全验证 | 需要账号本人完成官方验证 |
| `400 FAILED_PRECONDITION`、`User location is not supported for the API use` | 模型服务端识别的地区与网络路径 | 登录校验通过后仍可能被服务端拒绝 |
| `429 Individual quota reached` 或明确额度不足 | 当前方案剩余额度、刷新时间 | 换补丁或重复登录不能补充额度 |
| 超时、TLS 失败、代理连接失败 | 线路、代理配置和当前服务状态 | 先恢复稳定连接，再判断资格错误 |

Google 官方还区分账号关联地区、年龄和账号类型，不能只凭付款币种、浏览器能打开 Google 或代理节点名称判断。账号关联地区可在 [Google 服务条款页](https://policies.google.com/terms)核对；年龄相关要求见 [官方 FAQ](https://antigravity.google/docs/faq/)。

不要为了排查而删除整个配置目录或历史会话。本例没有清空账号数据，也没有改会员方案。

## 本例怎样定位到更新覆盖

2026-12-10 的日志先记录升级到 `2.39.0`，再出现以下顺序：

```text
callback_received
code_exchanged
reason=ineligible rpc=get_auth_status valid=false
failure_kind=ineligible last_step=code_exchanged outcome=error
```

这说明授权码交换已经完成，失败发生在后续资格校验阶段。HTTP 200 也不能直接当作登录成功：`GetAuthStatus` 本身可以成功返回一个“当前不可用”的结果。

同时对文件做了完整 SHA-256 和字节特征检查：2.39.0 原版含30个 `ineligible`，不含 `inexigible`，与之前修改后的文件不同。**匹配次数只是辅助信息，实际操作以完整哈希为准。**

本例还分别检查了系统路径与本地代理路径的出口国家，两者当时均为美国。出口检测只是辅助线索，不保证 Google 使用同一套地区判断，也不保证模型端可用。

## 已验证的精确构建

同一个版本号也可能存在不同构建。下表中的完整哈希才是随附脚本的写入白名单。

| App版本 | 文件大小（字节） | 等长替换次数 | 验证范围 |
|---|---:|---:|---|
| 2.39.0 / Windows x64 | 223221400 | 30 | 2026-12-10，登录校验与模型元数据读取 |
| 2.38.0 / Windows x64 | 219926168 | 28 | 2026-12-07的历史记录，曾验证真实模型回复；不代表新版或其他条件相同 |

**2.39.0 原版：**

```text
967e455eb334c50c37c213663dd805c78ddbf530f46c47c3ab16931541927f7c
```

**2.39.0 修改后：**

```text
e021a56e4faba0f102de7272b9f73b13ffa67238264360d8929e141676fe22d5
```

2.38.0 的对应白名单在 [脚本的 BUILDS 表](../scripts/antigravity_login_recovery.py)中。脚本不会因为某个未知文件恰好包含同名字符串就尝试修改它。

## 操作步骤

需要 Python 3.8+。以下命令在仓库根目录运行；无需安装第三方 Python 包。也可以仅下载脚本，调整命令中的相对路径。

### 1. 先做只读检查

```powershell
python .\scripts\antigravity_login_recovery.py inspect
```

默认目标是：

```text
%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe
```

自定义安装路径时明确指定：

```powershell
python .\scripts\antigravity_login_recovery.py inspect --server "D:\Apps\Antigravity\resources\bin\language_server.exe"
```

检查输出中的 `state`：`original` 为已知原版，`patched` 为已知修改版，`unknown` 为不支持的构建。已经是 `patched` 时，应按上方错误表继续排查，不要重复修改。

### 2. 从已知原版创建备份和准备副本

```powershell
python .\scripts\antigravity_login_recovery.py prepare
```

这一步**不覆盖安装文件**。默认在以下目录按版本保存原始备份、准备副本和不含账号数据的清单：

```text
%LOCALAPPDATA%\AntigravityLoginRecovery\2.39.0\
```

脚本只做等长 `ineligible` → `inexigible` 字节替换，保留文件长度，并要求生成副本的完整哈希也与白名单相符。已有不同内容的备份不会被覆盖。

可用 `--backup-dir "备份根目录"` 自定义位置；后续 Apply 和 Restore 必须使用同一目录。

### 3. 保存工作、手动退出反重力，再应用副本

```powershell
python .\scripts\antigravity_login_recovery.py apply
```

脚本会检查所选安装的前端与语言服务是否仍在运行，不会自动结束进程。写入前同时校验目标、原始备份和准备副本，再通过同目录暂存文件替换。若安装程序在操作期间更新了目标，脚本会停止，不覆盖新版本。

修改会改变文件哈希；若原文件带数字签名，修改也会使原签名不再匹配。这里没有提供预改好的 Google 可执行文件，仅提供可检查的操作脚本。

### 4. 分层确认结果

重新打开反重力，必要时按程序提示完成正常登录。检查时区分三层：

1. **登录状态**：客户端能否进入正常界面；诊断状态中是否为 `hasValidAuth=true`，而非仍为 `ineligible`。
2. **模型元数据**：模型列表能否读取。这一步不证明模型可以生成答案。
3. **真实生成**：需要时在程序内发一条短问题，确认收到正常回复。它会使用相应模型额度；若提示验证、地区或额度错误，回到上方对应分支排查。

本次2.39.0的后台验证只完成前两层，没有为验证额外发起模型生成请求。不要把它表述成“所有模型和所有地区都已可用”。

## 回滚

保存工作并手动退出反重力后执行：

```powershell
python .\scripts\antigravity_login_recovery.py restore
```

只会恢复校验通过的**同一构建**原始备份。未知文件或更新后的其他构建会被拒绝，避免把旧语言服务塞进新版程序。已经是原版时不重复写入。

## 下次更新后怎样处理

- 更新可能替换整个语言服务文件，之前的修改会被覆盖，本例已经实际遇到这一情况。
- 再次出现问题时，先看日志、版本和只读哈希检查结果。
- 白名单不认识的新构建需要重新评估，不能把“30次”或旧备份当作通用规则。
- 这里没有安装自动重打补丁、固定美国出口、开机自启或后台监控程序。

## 验证依据与来源

- [脱敏的2.39.0登录前后对照记录](antigravity-login-recovery-evidence.json)：原版日志为 `valid=false`，修改后安装文件连续三次返回有效登录态，模型元数据 HTTP 200；本次生成请求数为0。
- [Google Antigravity FAQ](https://antigravity.google/docs/faq/)：账号关联地区、年龄、账号类型与地理可用性。
- [社区方法的源代码](https://github.com/confeden/Antigravity/blob/main/src/patch_binary.rs)：字段等长更名的依据。本记录只使用资格字段更名，没有使用该项目的代理变量修改、进程终止或自动监控功能。

公开文档与辅助脚本不包含登录Cookie、OAuth验证码/令牌、签名验证链接、邮箱、完整公网IP或用户原始认证日志；原始和修改后的可执行文件也没有上传。

离线检查脚本行为：

```powershell
python -m unittest discover -s scripts -p "test_antigravity_login_recovery.py" -v
```

测试使用临时文件与模拟构建，覆盖备份、哈希拒绝、替换、回滚、程序占用和更新竞态，不接触实际安装或 Google 服务。

2026-12-11 辅助脚本验证：8项离线检查通过；在2.39.0原始备份上离线准备副本，生成哈希与上表一致；默认Inspect和Windows进程检查已做只读验证。本次整理没有再次修改安装文件或调用模型。
