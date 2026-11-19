# 马上对外交付 · 最小集合执行手册

对应差距清单第 7 节。优先走「一键交付」；打勾后再签客户验收。

## 主路径 A：纯内网离线大包（推荐给无外网客户）

在 GitHub Actions 跑 **Offline field bundle**，下载 Artifact `junstack-offline-field`（内含候选 zip、amd64 镜像、Docker 静态程序、一键脚本）。客户机不必预装 Docker。

现场：

```bash
tar -xzf junstack-offline-field.tgz
cd junstack-offline-field
# 把 IP/DNS 换成员工实际访问后台的地址（不含协议与端口）
sudo -E DELIVERY_HOST=192.168.x.x bash install-on-customer.sh
```

浏览器打开 `https://192.168.x.x/`。安装完成后，桌面客户端用的企业连接文件在：

`/opt/junstack-admin/config/enterprise-connection.praxis`

**只分发该 `.praxis` 文件**（经 SSH/SFTP 等可信渠道），不要分发整个 `config/`、私钥 `tls/key.pem`、`secrets.env` 或初始管理员凭据。控制台网页目前没有下载按钮。

未设 `DELIVERY_HOST` 时脚本仍可能猜一个 IP 用于浏览器提示，但**不会**自动写连接文件；确认地址后再导出（见下文）。

本地打包：`./scripts/pack-offline-field-bundle.sh /tmp/junstack-offline-field.tgz`（需能拉镜像；Apple Silicon 用 `DOCKER_PLATFORM=linux/amd64`）。

## 主路径 B：已有 Docker 的在线/半在线环境

现场已有 Docker / Docker Compose。安装后默认：**PostgreSQL**、**自签 HTTPS**、**密钥落盘**、反代下 **Secure Cookie**。

```bash
# 1) 解压候选包到新目录（勿覆盖已有安装）
python3 scripts/install-admin-release.py ./junstack-admin-candidate.zip /opt/junstack-admin

# 2) 一条命令：生成密钥 → 自签证书 → 迁移 → 起栈
#    员工访问地址请显式设置（写入证书 SAN，并自动导出连接文件）：
export DELIVERY_HOST=192.168.x.x
cd /opt/junstack-admin
python3 scripts/delivery-bootstrap.py
```

依赖：本机 `docker` / `docker compose`、`python3`、`openssl`。

然后：

1. 浏览器打开 `https://<服务器IP或主机名>/`（接受自签证书警告一次）。  
2. 用 `admin` / `Sun55kong!` 登录（本轮暂不强制改密；口令也写在 `config/BOOTSTRAP-ONCE.txt`）。  
3. **离线备份** `config/secrets.env` 与 `config/tls/`（加密密钥、服务密钥、数据库口令、自签证书）。  
4. 若已设 `DELIVERY_HOST`，取出 `config/enterprise-connection.praxis`，经可信渠道发给员工导入桌面客户端。  
5. 控制台上传许可证；用真实 Desktop 做联调勾选（见下文）。

二次执行 `delivery-bootstrap.py` **不会**轮换已有 `config/secrets.env` 与 TLS 证书。

### 旧部署 / 未指定地址 / 换证后导出连接文件

不重启服务、不换证、不迁库，仅从现有 `config/tls/cert.pem` 导出：

```bash
cd /opt/junstack-admin
python3 scripts/delivery-bootstrap.py --export-connection --host 192.168.x.x
```

地址必须能通过现有证书校验（SAN/CN）。换证后重新导出并分发；员工确认且探测通过后才会替换桌面端旧信任。

停止 / 再起（bootstrap 会写项目根目录 `.env`，一般不必再手传 `--env-file`）：

```bash
cd /opt/junstack-admin
docker compose -f deploy/docker-compose.delivery.yml down
docker compose -f deploy/docker-compose.delivery.yml up -d
# 若换库或怀疑 schema 未就绪，再执行一次：
# python3 scripts/delivery-bootstrap.py
```

### 仍须人工验收（无法装进默认配置）

- [ ] 许可证签发并在本环境上传成功  
- [ ] 个人端（Desktop）真实联调通过  
- [ ] （若走公司模型网关）已向客户说明临时容量并约定压测（见 §网关）

---

## 网关临时容量说明（写入客户说明）

当前网关为同步转发，单请求超时可达约 5 分钟，**无**产品级全局限流。千人若全走公司网关：

- **临时口径：** 首版按「工作时间同时推理会话不超过数十路」估算，超出可能出现排队或 502；扩容方式为增加管理端实例（共享同一 PostgreSQL）并在前置负载均衡。  
- **约定：** 交付后 2–4 周内安排登录风暴 + 网关并发 + 正文同步压测，再给出正式容量数字。

---

## 附录：不用 Compose 时的逐步排障

仅在无法使用 Docker 一键栈时按此手工做。

### A. PostgreSQL

```bash
export POSTGRES_MAINT_PASSWORD='替换为强密码'
docker compose -f deploy/docker-compose.postgres.yml up -d
export PGHOST=127.0.0.1 PGPORT=5432 PGDATABASE=junstack
export PGUSER=junstack_maint PGPASSWORD="$POSTGRES_MAINT_PASSWORD"
python3 scripts/migrate-postgres.py
# 创建 workdsh_app 后执行 deploy/postgres/runtime-grants.sql
```

管理端：`SPRING_PROFILES_ACTIVE=enterprise-postgres` + `JDBC_*`。

### B. HTTPS / Origin / Cookie

参考 `deploy/nginx-https.example.conf` 或交付栈内 `deploy/delivery/Caddyfile`。须传 `X-Forwarded-Proto https`。一键栈默认留空 `WORKDSH_ADMIN_WEB_ORIGIN`，由请求 Host 推断。

### C. 口令与密钥

```bash
python3 scripts/generate-field-secrets.py \
  --bootstrap-email admin \
  --origin https://admin.example.com \
  > /secure-path/junstack-admin.env
```

空库首次启动默认 `admin` / `Sun55kong!`（可用环境变量覆盖）；本轮暂不强制首次改密。

### D. 交付签字前自检

- [ ] 未使用 H2 作为客户生产库  
- [ ] HTTPS 可访问（自签可接受警告）  
- [ ] 能用 `admin` / `Sun55kong!` 登录（本轮暂不强制改密）  
- [ ] `config/secrets.env`（或等价三项密钥）已离线备份  
- [ ] 许可证上传成功  
- [ ] 个人端联调清单全部勾选  
- [ ] 客户已看到网关临时容量说明（若使用网关）
