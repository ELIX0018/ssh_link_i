# SSH 端口通讯工具

一个基于 Python 和 Vue 构建的在线 SSH 端口通讯工具，支持实时 SSH 终端连接、用户认证、密钥保存等功能。

## 功能特性

- **实时 SSH 终端**：支持密码和私钥两种认证方式
- **WebSocket 通讯**：实时双向通讯，流畅的终端体验
- **用户系统**：注册/登录，JWT 认证
- **密钥管理**：保存 SSH 连接信息（密码或私钥），与账户绑定
- **密钥登录**：登录后自动使用保存的密钥连接

## 技术栈

### 后端
- Python 3.8+
- Flask (Web框架)
- Flask-SocketIO (WebSocket通讯)
- Flask-SQLAlchemy (数据库ORM)
- Flask-JWT-Extended (JWT认证)
- paramiko (SSH客户端)
- SQLite (数据库)

### 前端
- Vue 3
- Vite
- Vue Router
- Axios
- Socket.IO Client
- xterm.js (终端组件)

## 项目结构

```
ssh_tool/
├── backend/                 # Python 后端
│   ├── __init__.py
│   ├── app.py              # 主应用文件
│   ├── config.py           # 配置文件
│   ├── models.py           # 数据库模型
│   ├── run.py              # 启动入口
│   └── requirements.txt    # Python 依赖
├── frontend/                # Vue 前端
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.js
│       ├── App.vue
│       ├── router/
│       │   └── index.js
│       └── components/
│           ├── Login.vue
│           ├── Register.vue
│           ├── SSH.vue
│           └── KeyManagement.vue
└── README.md
```

## 安装与运行

### 1. 后端安装

```bash
cd backend
```

进入后端目录并安装依赖：

```bash
cd backend
pip install -r requirements.txt
```

启动后端服务：

```bash
python run.py
```

后端将在 `http://localhost:5000` 启动。

### 2. 前端安装

打开新的终端，进入前端目录：

```bash
cd frontend
```

安装依赖：

```bash
npm install
```

启动前端开发服务器：

```bash
npm run dev
```

前端将在 `http://localhost:3000` 启动。

### 3. 访问应用

打开浏览器访问 `http://localhost:3000`

## 使用说明

### 第一次使用：

1. **注册账户**：访问 `/register 页面，创建账户
2. **登录**：使用注册的账户登录
3. **连接 SSH**：
   - 手动输入主机地址、端口、用户名和密码/私钥
   - 或选择已保存的密钥进行快速连接
4. **保存密钥**：
   - 勾选"保存密钥"选项
   - 输入密钥名称
   - 下次登录后可直接使用保存的密钥连接

### 密钥管理

- 访问 `/keys` 页面可以管理所有保存的密钥
- 支持添加、编辑、删除密钥
- 密钥与用户账户绑定，登录后可访问

## API 接口

### 认证接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/register | 用户注册 |
| POST | /api/login | 用户登录，返回JWT |
| GET | /api/user | 获取当前用户信息 |

### 密钥管理接口 (需要JWT认证)

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/ssh-keys | 获取所有密钥 |
| POST | /api/ssh-keys | 创建新密钥 |
| GET | /api/ssh-keys/<id> | 获取单个密钥 |
| PUT | /api/ssh-keys/<id> | 更新密钥 |
| DELETE | /api/ssh-keys/<id> | 删除密钥 |
| POST | /api/ssh-keys/<id>/connect | 获取连接信息（含敏感信息） |

### WebSocket 事件

| 事件名 | 方向 | 说明 |
|--------|------|------|
| authenticate | 客户端→服务端 | 认证 WebSocket 连接 |
| ssh_connect | 客户端→服务端 | 发起 SSH 连接 |
| ssh_input | 客户端→服务端 | 发送终端输入 |
| ssh_resize | 客户端→服务端 | 调整终端大小 |
| ssh_disconnect | 客户端→服务端 | 断开 SSH 连接 |
| ssh_connected | 服务端→客户端 | SSH 连接成功 |
| ssh_output | 服务端→客户端 | SSH 终端输出 |
| ssh_error | 服务端→客户端 | SSH 错误信息 |
| ssh_disconnected | 服务端→客户端 | SSH 已断开 |

## 注意事项

1. **安全性**：
   - 密码和私钥会以明文形式存储在数据库中，生产环境建议加密存储
   - 建议在生产环境使用 HTTPS
   - JWT 密钥请自行修改为安全的随机值

2. **私钥格式**：
   - 目前支持 RSA 格式的私钥
   - 私钥需要包含完整的 `-----BEGIN RSA PRIVATE KEY-----` 和 `-----END RSA PRIVATE KEY-----` 标记

3. **生产环境部署**：
   - 建议使用 Gunicorn + Nginx 部署后端
   - 数据库建议使用 PostgreSQL 或 MySQL 替代 SQLite
   - 配置适当的日志记录
   - 实现适当的 CORS 配置

## 开发说明

### 后端开发

- 主要逻辑在 `app.py` 中
- `SSHClient` 类封装了 paramiko 的 SSH 连接
- `models.py` 定义了数据库模型
- `config.py` 包含配置项

### 前端开发

- `SSH.vue` 包含终端组件，使用 xterm.js 渲染终端
- WebSocket 通讯通过 socket.io-client 实现
- 路由守卫在 `router/index.js` 中配置

## License

MIT
