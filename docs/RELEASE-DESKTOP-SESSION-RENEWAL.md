# junstack 企业控制台：桌面会话续期

同步来源：`praxis-enterprise`《开物 Praxis 企业控制台 v3.1.1 变更记录》中的桌面会话续期能力。

## 解决什么问题

桌面端企业登录会话创建后约 12 小时失效。支持续期的桌面客户端可在到期前请求延长同一次登录。续期不是永久登录，也不能恢复已过期会话。

离线 HTTPS 与 `enterprise-connection.praxis` 机制不变；仅为续期升级时，不必重新导出或导入连接文件。续期需要桌面端也支持该接口。

## 服务端改动

- `AuthController`：`POST /api/auth/desktop/renew`（`Authorization: Bearer`），成功返回 `expiresAt`（Unix 毫秒），并设 `Cache-Control: no-store`。
- `AuthService`：新建桌面会话返回 `expiresAt` / `renewalLimit`；初始 12 小时；剩余 4 小时内可续到「续期后 12 小时」，但不超过首次登录后 72 小时。不签发新令牌。管理网页会话不可用此接口。
- PostgreSQL 迁移 `V010__desktop_session_renewal.sql`：为 `auth_sessions` 增加可空列 `desktop_renewal_limit`。未迁则 PostgreSQL 启动明确报错；非 PostgreSQL 由启动时补列。

## 已部署客户升级

1. 解包含本改动的交付包；PostgreSQL 先跑迁移再启控制台（一键启动已按此顺序）。
2. 员工用支持续期的桌面端重新登录一次（旧会话无续期上限）。
3. 验收：续期窗口内有效期延长；退出后原令牌不能续期。
