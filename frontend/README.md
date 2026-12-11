# AIer Frontend

Vue 3 + Vite 前端工程。生产环境由多阶段 Docker 构建，最终由 Nginx 托管 `dist/`。

## 本地开发

```bash
npm install
npm run dev
```

开发服务器默认运行在 `http://localhost:5173`，并通过 Vite 代理把 `/api` 转发到 `http://localhost:8081`。

## 生产构建

```bash
npm run build
```

构建产物输出到 `frontend/dist/`。Docker Compose 中的 `frontend` 服务会使用 `frontend/Dockerfile` 自动完成构建。

## 目录

- `src/components/`：组件树，包含登录、主布局、聊天、审批卡片、模型配置和状态页。
- `src/composables/`：鉴权、Toast、审批提示音等组合式逻辑。
- `src/services/`：会话存储和 HTTP 请求封装，支持 access token 过期后自动刷新。
- `src/utils/`：Markdown 渲染、SSE 解析和格式化函数。
- `legacy/`：重构前的单文件原生 HTML/JS 页面与旧 Nginx 配置归档。
