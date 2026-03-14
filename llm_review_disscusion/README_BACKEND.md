# LLM 讨论评价系统 - 纯后端

本 Django 项目已改为**纯后端**，仅提供 REST API，不再渲染任何用户端 HTML 页面。

## 提供的接口

| 类型 | 路径 | 说明 |
|------|------|------|
| API | `/api/` | Djoser JWT、用户、讨论等 |
| API | `/api/users/me/` | 当前用户信息 |
| API | `/api/users/me/avatar/` | 头像上传 |
| API | `/api/voice/upload/` | 声纹上传 |
| API | `/api/discussions/` | 讨论相关（列表、详情、发言、浏览历史等） |
| API | `/api/pipeline/tasks/` | 流水线任务 CRUD、启动、确认讨论 |
| 管理 | `/admin/` | Django 后台 |
| 管理 | `/manage/` | 自定义管理后台（班级、用户等） |
| 根路径 | `/` | JSON 说明 |

## 前端

页面由 **Vue 前端项目**（`django_hmxy/frontend`）负责，通过 API 与后端交互。

## 静态资源

原 `static/images/icons/` 等已复制到 Vue 项目的 `frontend/public/images/icons/`，供前端使用。

## 模板保留说明

- `templates/` 下用户端模板（login、home、discussions 等）已不再被使用，可保留作参考或删除。
- `manage_app` 相关模板仍在使用，供管理后台渲染。
- `pipeline_list.html`、`pipeline_task_detail.html` 等流水线页面已移除，流水线 UI 需在前端实现。
