# junstack：离线内网企业连接方案（控制台交付侧）

记录范围：本仓库（企业控制台 / 离线交付）。桌面客户端导入与定向 TLS 验证在 Desktop 仓库实现，不在此改。

## 目标

客户离线内网往往只有自签证书。浏览器可手动接受警告，桌面客户端不能靠同一操作自动信任。方案保留 HTTPS：管理员从安装目录取出企业连接文件，经可信渠道发给员工；文件声明「连哪个地址」以及「信任哪张服务器公开证书」。

连接文件不是邀请码、许可证或账号。决定客户端信任哪台服务器，故不得从不可信渠道随意下载后直接信任。

## 文件协议

UTF-8 JSON，`version` 为 `1`：

```json
{
  "version": 1,
  "backendUrl": "https://192.168.1.20",
  "serverCertificatePem": "<单张服务器公开证书 PEM>"
}
```

- `backendUrl`：HTTPS 入口（默认端口 443）；不含用户信息、查询或片段。`--host` 不支持自定义端口。
- `serverCertificatePem`：公开证书，不是私钥；无口令、令牌或许可证。

落盘路径：`config/enterprise-connection.praxis`。

## 本仓库改动

- `scripts/delivery-bootstrap.py`：主机规范化；显式 `DELIVERY_HOST` 写入新自签 SAN；完整证书对复用，缺一半则拒绝静默覆盖；`--export-connection --host` 仅导出（先于 Docker/JAR 检查）；栈启动后仅在显式 `DELIVERY_HOST` 时写连接文件；导出前用 OpenSSL 校验用途、有效期与地址，失败不覆盖旧文件。
- `deploy/offline/install-on-customer.sh`：区分管理员指定与脚本猜测；猜测地址可用于提示与 `DELIVERY_TLS_HOST`（SAN），不自动写连接文件。
- `scripts/pack-offline-field-bundle.sh`、`deploy/IMMEDIATE-DELIVERY.md`：补充文件位置、可信分发、旧部署导出说明。
- `scripts/test-delivery-connection.py` + CI：导出回归（复用、错误地址不覆盖、过期证书、地址格式、自动导出条件）。

未改 Java 业务接口、数据库、账号权限、许可证或 Caddy/Compose 默认配置。

## 管理员操作摘要

```bash
# 首次（推荐显式地址）
sudo -E DELIVERY_HOST=192.168.1.20 bash install-on-customer.sh

# 旧部署 / 补导出
cd /opt/junstack-admin
python3 scripts/delivery-bootstrap.py --export-connection --host 192.168.1.20
```

只分发 `.praxis`；备份仍须包含 `secrets.env` 与 `tls/`（勿把私钥当连接文件发出）。

## 正式交付前仍要验收（跨仓库）

1. 目标离线内网：部署 → 取文件 → 桌面导入 → 成员登录与协作回归。
2. 错误证书、换证重导、导入失败不丢旧配置。
3. 未导入文件的原有受信任 HTTPS、个人模式回归。
