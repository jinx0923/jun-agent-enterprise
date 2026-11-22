# junstack：离线内网企业连接方案与实际改动

记录日期：2026 年 11 月 19 日  
同步来源：`praxis-enterprise`《开物 Praxis：离线内网企业连接方案与实际改动》  
范围：本仓库为企业控制台交付脚本（后台侧 §4）。桌面客户端导入与定向 TLS 验证在 Desktop / Praxis 仓库实现，不在此改。  
当前状态（后台侧）：功能已实现，自动化测试已通过。桌面正式安装包与目标离线内网联调仍待跨仓库验收。

## 1. 为什么改，改成什么样

不少客户在离线内网部署，没有自己的证书体系。控制台原本就能自动生成自签证书，但浏览器里手动接受警告，并不能让桌面客户端自动信任同一张证书。让每个员工自行安装证书，培训和现场支持成本都高。

选定方案是保留 HTTPS，让管理员从安装目录取出一份企业连接文件，通过可信渠道发给员工。文件告诉客户端「连哪个地址」以及「怎样确认它是管理员指定的服务器」。员工导入一次，确认地址，之后继续用自己的企业账号登录，不用改系统证书。没有改成明文 HTTP，也没有关闭证书验证。

连接文件不是邀请码、许可证或账号。拿到文件不代表登录成功，也不授予组织或业务权限。因为它决定客户端信任哪台服务器，员工只应使用管理员通过可信渠道发来的文件，不应从尚未验证身份的网站下载后直接信任。

## 2. 管理员和员工如何使用

### 管理员：首次部署

1. 安装时指定 `DELIVERY_HOST`，值是员工访问后台实际使用的内网 IP 或 DNS 主机名，不含协议、端口或路径。离线一键包例如：

   ```bash
   sudo -E DELIVERY_HOST=192.168.1.20 bash install-on-customer.sh
   ```

2. 安装脚本完成后会打印连接文件路径。默认安装目录下是 `/opt/junstack-admin/config/enterprise-connection.praxis`。**目前控制台网页没有下载按钮**，管理员通过 SSH/SFTP 等方式从服务器取出。
3. 只分发 `.praxis` 文件，不分发整个 `config` 目录，不发私钥 `config/tls/key.pem`、密钥文件 `config/secrets.env` 或初始管理员凭据。

### 管理员：旧部署、未指定地址或换证后

用包含本次更新的 `delivery-bootstrap.py`，在部署目录执行：

```bash
cd /opt/junstack-admin
python3 scripts/delivery-bootstrap.py --export-connection --host 192.168.1.20
```

此操作使用已有证书，不重启服务、不迁移数据库、不更换证书。地址必须能通过现有证书的校验。尽量沿用旧客户端正在使用的地址。更换证书后，重新导出并分发新文件；员工确认且探测通过后才会替换旧信任。

### 员工：桌面客户端

打开包含本功能、且企业连接插件可用的客户端，选择「企业登录 → 导入企业连接文件」。选中管理员发来的 `.praxis` 文件，核对地址并点「确认并验证」；客户端确认后台身份后才进入登录页。重启客户端后仍保留已验证的配置，员工无需每次重新导入。

## 3. 文件协议

文件是 UTF-8 JSON，版本为 `1`。示例仅展示结构，不是真实连接文件：

```json
{
  "version": 1,
  "backendUrl": "https://192.168.1.20",
  "serverCertificatePem": "<单张服务器公开证书 PEM>"
}
```

- `backendUrl` 是 HTTPS 入口，不是网页子路径；不能带用户信息、查询参数或片段。桌面端按规范化后的完整入口（协议、主机和端口）绑定信任。后台现有一键交付导出默认 HTTPS 端口 443，`--host` 不支持指定端口。
- `serverCertificatePem` 是公开证书，不是私钥。文件没有密码、访问令牌、许可证或模型 Key。

## 4. 后台实际修改（本仓库）

- `scripts/delivery-bootstrap.py`：增加地址规范化和输入校验；显式指定的地址纳入新自签证书的 SAN。已有完整证书与私钥时复用；只剩其中一个时提示恢复，不静默覆盖。导出前使用 OpenSSL 确认证书的用途、有效期与地址；失败不替换已导出的文件。
- 同一脚本增加 `--export-connection --host ...` 与内部 `--skip-connection-export`。仅导出分支在 Docker、JAR、前端以及数据库初始化检查之前执行；从现有的 `config/tls/cert.pem` 读取公开证书，用同目录临时文件生成 JSON，再原子替换 `config/enterprise-connection.praxis`。正常启动分支在栈启动后写文件。
- `deploy/offline/install-on-customer.sh`：区分管理员明确指定的地址和脚本猜测的地址。安装仍可用猜测的地址启动（仍写入证书 SAN），但通过 `--skip-connection-export` 不会自动生成连接文件；终端会提示管理员确认地址后单独导出。
- `scripts/pack-offline-field-bundle.sh`、`deploy/IMMEDIATE-DELIVERY.md`：补充文件位置、可信分发、旧部署导出、换证和使用说明。
- `scripts/test-delivery-connection.py`、`.github/workflows/ci.yml`：加入导出回归测试及 CI 执行步骤；覆盖原证书复用、错误地址不覆盖旧文件、过期证书、地址格式及自动导出条件。
- `docs/OFFLINE-ENTERPRISE-CONNECTION-PLAN.md`：保存方案和待验收事项（本文档）。

没有修改 Java 业务接口、数据库结构、账号权限、许可证逻辑或仓库里的 Caddy／Compose 默认配置。

## 5. 桌面端实际修改（不在本仓库）

以下记录来自 Praxis 桌面端实现，便于联调对照；本仓库不包含这些文件。

- `apps/desktop/src/connection-entry.ts`：企业入口在企业插件可用时显示「导入企业连接文件」。`workdsh-main.ts` 在 Electron 主进程打开系统文件选择器和确认框，展示服务器地址；打包时预置锁定地址的客户端，只接受与预置地址相同的文件。
- `apps/desktop/src/enterprise-connection-file.ts`：限制文件大小（24 KiB）和证书字段大小（16 KiB），严格检查版本、字段、单张 PEM 证书及 HTTPS 入口。地址与证书作为同一条配置原子写入 `enterprise-backend.json`；兼容旧版只有 `{ "backend": "..." }` 的配置。
- `apps/desktop/src/enterprise-transport.ts`：导入时匿名请求 `GET /api/auth/me`，只接受 HTTPS 验证成功且返回预期的未登录状态 `401`。探测最多 10 秒。用独立的 Node `https.request` 定向信任导入证书，比对 SHA-256 指纹；拒绝重定向和 HTTP。
- `apps/desktop/src/enterprise-auth.ts`：登录、核验、退出与协作／附件／正文同步共用定向验证入口。
- 桌面测试与 README：覆盖导入生命周期、错误证书拒绝、预置地址限制等。

## 6. 对现有功能的影响与边界

- 个人模式不使用这套连接文件。原有可被客户端信任的 HTTPS 地址可以继续手填或预置，不要求导入。此功能不扩大 HTTP 使用范围。
- 同一后台地址仅更换证书时，仍使用原来的企业工作区和设备记录。换 IP、改域名、改协议或端口时，客户端会把它视为另一个后台。
- 企业登录、协作和会话同步仍需原有插件、成员权限和许可证；导入只处理服务器身份信任。
- 普通浏览器不会信任桌面端导入的证书；单独配置的企业模型 API 不走这套信任。第一版不包含控制台网页下载、无感证书轮换或正式安装包发布。

## 7. 验证结果（后台侧）

- `python3 scripts/test-delivery-connection.py`：导出复用、错误地址不覆盖、过期证书拒绝、主机格式校验、显式地址才自动导出。
- `python3 scripts/test-admin-release.py`：交付包边界。
- `bash -n`：安装与离线打包脚本语法。
- CI：Admin CI 执行上述连接导出测试。

## 8. 正式交付前仍要验收（跨仓库）

1. 先修通独立 macOS 打包并生成 Windows 安装包；不能以本机开发启动代替正式安装验收。
2. 在目标离线内网，用没装该证书的 Windows 和 macOS，从服务器部署、取文件开始，跑通导入、成员登录、协作收发及附件、正文同步和退出。
3. 实测启用许可证、错误证书、换证重导、重启后配置恢复，以及导入失败不丢旧配置。
4. 分别回归未导入文件的原有受信任 HTTPS 登录、个人模式和已有企业工作区。以上通过后再交付客户。
