# LLM 讨论评价系统 - Vue 前端

基于 Vue 3 + Vue Router + Vuex + Tailwind CSS 的前端项目，与 `llm_review_disscusion` 后端 API 对接。

## 技术栈

- Vue 3
- Vue Router 4
- Vuex 4
- Axios
- Tailwind CSS 3
- PostCSS + Autoprefixer
- Toastify-js（消息提示）

## 开发

```bash
npm install
npm run serve
```

前端默认运行在 `http://localhost:8080`，API 请求会代理到 `http://127.0.0.1:8000`（Django 后端）。

需确保 Django 后端已启动（如 `python manage.py runserver`）。

## 构建

```bash
npm run build
```

输出在 `dist/` 目录，可部署到 Django 的静态目录或 Nginx 等。

## 环境变量

- `VUE_APP_DJANGO_URL`：Django 后端地址，开发时默认 `http://127.0.0.1:8000`，用于流水线、参考文档等链接。

## 功能页面对应

| 页面       | 路由                         | 说明               |
|------------|------------------------------|--------------------|
| 登录       | `/login`                     | JWT 登录，accessToken |
| 首页       | `/`                          | 轮播、平台特色、功能入口 |
| 我参与的讨论 | `/discussions/student/mine` | 学生讨论列表       |
| 讨论详情   | `/discussions/student/mine/:id` | 学生讨论详情       |
| 我相关的讨论 | `/discussions/teacher/mine` | 教师讨论列表（可编辑评价） |
| 全部讨论   | `/discussions/teacher/all`   | 教师浏览其他教师讨论 |
| 浏览历史   | `/browse-history`            | 浏览记录           |
| 上传声纹   | `/voice-upload`              | 声纹上传           |
| 个人中心   | `/profile`                   | 用户信息、头像上传 |

流水线、参考文档、智能对话等仍跳转到 Django 原页面（需同域或配置 `VUE_APP_DJANGO_URL`）。
