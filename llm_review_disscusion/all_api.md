# 📡 后端 API 接口说明

> 本文档描述当前项目中与业务相关的后端 API，不含 Django 管理端与静态页面路由。  
> **Base URL**：以站点根路径为准，如 `https://your-domain.com`，接口前缀为 `/api/` 或 `/api/discussions/`。

**📊 API 总览**：

| 分类 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 认证 | POST | `/api/jwt/create/` | 获取 JWT token |
| 认证 | POST | `/api/jwt/refresh/` | 刷新 token |
| 认证 | GET | `/api/users/me/` | 当前用户信息（含 avatar_url、任教班级等） |
| 认证 | POST | `/api/users/me/avatar/` | 上传头像 |
| 讨论 | GET | `/api/discussions/student/mine/` | 学生 · 我参与的讨论列表 |
| 讨论 | GET | `/api/discussions/student/mine/<id>/` | 学生 · 讨论详情（不含发言，需再请求 utterances） |
| 讨论 | GET | `/api/discussions/student/mine/<id>/utterances/` | 学生 · 该场讨论的发言列表（懒加载） |
| 讨论 | GET | `/api/discussions/teacher/mine/` | 教师 · 自己相关的讨论列表 |
| 讨论 | GET | `/api/discussions/teacher/mine/<id>/` | 教师 · 讨论详情（不含发言，需再请求 utterances） |
| 讨论 | GET | `/api/discussions/teacher/mine/<id>/utterances/` | 教师 · 该场讨论的发言列表（懒加载） |
| 讨论 | PATCH | `/api/discussions/teacher/mine/<id>/` | 教师 · 修改评价 |
| 讨论 | GET | `/api/discussions/teacher/all/` | 教师 · 所有其他教师相关的讨论列表 |
| 讨论 | GET | `/api/discussions/teacher/all/<id>/` | 教师 · 所有其他教师相关讨论详情（只读，不含发言） |
| 讨论 | GET | `/api/discussions/teacher/all/<id>/utterances/` | 教师 · 该场讨论的发言列表（懒加载） |
| 讨论 | GET | `/api/discussions/browse-history/` | 浏览历史列表 |

**💾 缓存说明**：上述讨论相关的**列表、详情、发言、浏览历史**等 GET 接口均使用 **Redis** 缓存。请求时先查缓存，命中则直接返回；未命中则查询数据库并回写缓存。列表/浏览历史缓存 2 分钟，详情/发言缓存 5 分钟。教师 PATCH 某条讨论成功后，该讨论的详情与发言缓存会立即失效，下次 GET 将返回最新数据。

---

## 📑 目录

1. [🔐 认证方式](#1-认证方式)
   - [🔑 JWT 登录与刷新](#11-jwt-登录与刷新)
   - [👤 当前用户信息](#12-当前用户信息)
   - [🖼️ 头像上传](#13-头像上传)
2. [💬 讨论相关 API](#2-讨论相关-api)
   - [📋 学生 · 我参与的讨论列表](#21-学生--我参与的讨论列表)
   - [📄 学生 · 讨论详情与发言懒加载](#22-学生--讨论详情与发言懒加载)
   - [📋 教师 · 自己相关的讨论列表](#23-教师--自己相关的讨论列表)
   - [📝 教师 · 讨论详情与修改评价、发言懒加载](#24-教师--讨论详情与修改评价发言懒加载)
   - [📂 教师 · 所有其他教师相关的讨论](#25-教师--所有其他教师相关的讨论)
   - [🕐 浏览历史列表](#26-浏览历史列表)
3. [📖 通用说明](#3-通用说明)
   - [⏳ 关于懒加载](#关于懒加载)
   - [🗄️ 关于 Redis 缓存](#关于-redis-缓存)
   - [🔢 什么是 N+1 查询](#什么是-n1-查询)
   - [⚡ 项目查询优化总结](#项目查询优化总结)

---

## 1. 🔐 认证方式

接口使用 **JWT** 认证（项目集成 Djoser），前端需先调用登录接口获取 token，再在请求头中携带。

### 1.1 🔑 JWT 登录与刷新

| 用途     | 路径（示例）     | 说明 |
|----------|------------------|------|
| 获取 token | `POST /api/jwt/create/` | 请求体：`username`, `password`；返回 `access`, `refresh` |
| 刷新 token | `POST /api/jwt/refresh/` | 请求体：`refresh`；返回新的 `access` |

### 1.2 👤 当前用户信息

| 项目 | 说明 |
|------|------|
| **方法** | `GET` |
| **路径** | `/api/users/me/` |
| **权限** | 需在 Header 中带 `Authorization: JWT <access>` |

**响应字段**（200）：

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | int | 用户主键 |
| `username` | str | 用户名（学号或工号） |
| `email` | str | 邮箱 |
| `user_type` | str | 用户类型：`teacher` / `student` |
| `display_name` | str | 显示名（学生为姓名，教师为姓名） |
| `avatar_url` | str | 头像完整 URL；无头像时返回默认头像 URL（如 `avatars/dog_head.png`） |
| `date_joined` | str | 注册时间（ISO 格式） |
| `is_staff`, `is_active` | bool | 状态字段 |

**学生**额外返回：

| 字段 | 说明 |
|------|------|
| `student_class_id` | 所属班级 ID |
| `student_class_name` | 所属班级名称 |
| `group_id` | 组号 |
| `group_inner_id` | 组内号 |
| `teachers` | 任课教师列表：`[{ "teacher_id", "teacher_name", "subject" }]` |

**教师**额外返回：

| 字段 | 说明 |
|------|------|
| `teaching_classes_subjects` | 任教班级及科目：`[{ "class_id", "class_name", "subject" }]` |

### 1.3 🖼️ 头像上传

上传当前用户头像，需 JWT 认证。文件按学号/工号命名并更新数据库。

| 项目 | 说明 |
|------|------|
| **方法** | `POST` |
| **路径** | `/api/users/me/avatar/` |
| **权限** | 已登录用户 |
| **Content-Type** | `multipart/form-data` |
| **请求体** | 表单字段 `avatar`（图片文件） |
| **支持格式** | `image/jpeg`, `image/png`, `image/gif`, `image/webp` |

**成功响应**（200）：

```json
{
  "avatar_url": "https://your-domain.com/media/avatars/学号或工号_xxx.jpg"
}
```

**失败响应**（400）：

```json
{
  "error": "请选择要上传的图片"
}
```
或
```json
{
  "error": "仅支持 JPG、PNG、GIF、WebP 格式"
}
```

---

**讨论相关接口**均要求已登录，并在请求头中携带：

```http
Authorization: JWT <access_token>
Content-Type: application/json
```

未携带或 token 无效时返回 `401`；身份与资源不匹配时返回 `403` 或 `404`。

---

## 2. 💬 讨论相关 API

所有讨论接口前缀为：**`/api/discussions/`**。

---

### 2.1 📋 学生 · 我参与的讨论列表

获取当前登录学生**参与过的讨论**分页列表。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/student/mine/` |
| **权限** | 仅**学生**（按学号识别）；非学生返回 `403` |
| **筛选** | Query 参数（可选）：见下方「列表通用筛选」 |

**列表通用筛选**（学生列表与教师 mine/all 列表均支持）：

| 参数     | 类型 | 说明 |
|----------|------|------|
| `page`   | int  | 页码，从 1 开始 |
| `days`   | int  | 只保留最近 N 天内的讨论（与 weeks/months 三选一） |
| `weeks`  | int  | 只保留最近 N 周内的讨论 |
| `months` | int  | 只保留最近 N 个月内的讨论（按 30 天/月） |
| `timestamp_after` | int | 自定义时间下界（Unix 秒），只保留 timestamp ≥ 此值的讨论 |
| `timestamp_before` | int | 自定义时间上界（Unix 秒），只保留 timestamp ≤ 此值的讨论 |
| `limit`  | int  | 最多返回条数（在时间筛选之后再截断） |
| `name`   | str  | 按参与人/教师姓名、学号或工号模糊筛选（匹配 student_name、student_id、speaker_name、teacher_name、teacher_id） |

**响应说明**：列表项为**摘要**，每条讨论的 `utterances` 恒为 `[]`（不返回发言内容）；`participants` 仅含简要字段：`id`, `speaker_name`, `group_inner_id`, `student_id`, `student_name`, `avatar_url`。

**响应示例**（200）：

```json
{
  "student": {
    "student_id": "学号",
    "student_name": "姓名"
  },
  "count": 100,
  "total_pages": 9,
  "current_page": 1,
  "page_size": 12,
  "next": "http://...",
  "previous": null,
  "results": [
    {
      "id": "讨论UUID",
      "timestamp": "Unix 时间戳字符串",
      "subject": "讨论主题",
      "group_id": "组别ID",
      "school_class_id": "班级ID",
      "school_class_name": "班级名称（如：一班）",
      "teacher_name": "教师姓名",
      "participant_count": 4,
      "total_utterances": 120,
      "teacher_group_evaluation": "",
      "ai_group_evaluation": "",
      "utterances": [],
      "participants": [
        {
          "id": 1,
          "speaker_name": "发言名",
          "group_inner_id": 1,
          "student_id": "学号",
          "student_name": "姓名",
          "avatar_url": "头像 URL"
        }
      ],
      ...
    }
  ]
}
```

无参与记录时仍返回 200，`results` 为空数组，`count` 为 0。

---

### 2.2 📄 学生 · 讨论详情与发言懒加载

获取**某一场**讨论的详情（当前学生必须参与过该讨论）。为减轻首屏负载，**详情接口不包含发言内容**，`discussion.utterances` 恒为 `[]`；发言需单独请求「发言列表」接口（懒加载）。

#### GET 讨论详情

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/student/mine/<discussion_id>/` |
| **权限** | 仅**学生**，且仅能查看**自己参与过的**讨论；未参与或非学生返回 403/404 |

**路径参数**：`discussion_id` — 讨论主键（UUID 字符串）

**响应**（200）：`discussion` 含完整小组指标、`participants` 等，但 **`discussion.utterances` 为 `[]`**。若需发言记录，请再请求下方「GET 发言列表」。

```json
{
  "student": {
    "student_id": "学号",
    "student_name": "姓名"
  },
  "discussion": {
    "id": "讨论UUID",
    "timestamp": "Unix 时间戳字符串",
    "subject": "讨论主题",
    "group_id": "组别ID",
    "school_class_id": "班级ID",
    "school_class_name": "班级名称（如：一班）",
    "teacher_name": "教师姓名",
    "teacher_avatar_url": "教师头像完整 URL",
    "participant_count": 4,
    "total_utterances": 120,
    "teacher_group_evaluation": "教师小组评价内容",
    "ai_group_evaluation": "AI 小组评价",
    "utterances": [],
    "participants": [
      {
        "id": 1,
        "student_id": "学号",
        "student_name": "姓名",
        "speaker_name": "发言名",
        "avatar_url": "参与者头像完整 URL",
        "teacher_evaluation": "教师评价",
        "teacher_suggestion": "教师建议",
        ...
      }
    ],
    ...
  }
}
```

#### GET 发言列表（懒加载）

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/student/mine/<discussion_id>/utterances/` |
| **权限** | 同「讨论详情」，仅参与该讨论的学生可访问 |

**响应**（200）：

```json
{
  "utterances": [
    {
      "sequence": 1,
      "speaker_name": "发言人",
      "text": "发言内容",
      "tag_code": "fR",
      "time_start": "0:00",
      "time_end": "0:05",
      "annotation_reason": ""
    }
  ]
}
```

**说明**：讨论详情中的 `discussion.teacher_avatar_url`、`participants[].avatar_url` 为完整 URL，无头像时返回默认头像 URL。

---

### 2.3 📋 教师 · 自己相关的讨论列表

获取当前登录教师**所教班级**下的所有讨论分页列表。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/teacher/mine/` |
| **权限** | 仅**教师**（按工号识别）；非教师返回 `403` |
| **筛选** | Query 参数（可选）：与「列表通用筛选」完全一致（`page`, `days`, `weeks`, `months`, `timestamp_after`, `timestamp_before`, `limit`, `name`） |

**响应说明**：列表项为摘要，每条讨论的 `utterances` 恒为 `[]`；`participants` 仅含 `id`, `speaker_name`, `group_inner_id`, `student_id`, `student_name`, `avatar_url`。

**响应示例**（200）：

```json
{
  "teacher": {
    "teacher_id": "工号",
    "teacher_name": "姓名"
  },
  "count": 50,
  "total_pages": 5,
  "current_page": 1,
  "page_size": 12,
  "next": "http://...",
  "previous": null,
  "results": [
    {
      "id": "讨论UUID",
      "timestamp": "Unix 时间戳字符串",
      "subject": "讨论主题",
      "group_id": "组别ID",
      "school_class_id": "班级ID",
      "school_class_name": "班级名称（如：一班）",
      "teacher_name": "教师姓名",
      "participant_count": 4,
      "total_utterances": 120,
      "teacher_group_evaluation": "",
      "ai_group_evaluation": "",
      "utterances": [],
      "participants": [
        {
          "id": 1,
          "speaker_name": "发言名",
          "group_inner_id": 1,
          "student_id": "学号",
          "student_name": "姓名",
          "avatar_url": "头像 URL"
        }
      ],
      ...
    }
  ]
}
```

教师未关联任何班级时仍返回 200，`results` 为空数组。

---

### 2.4 📝 教师 · 讨论详情与修改评价、发言懒加载

获取某场讨论的详情，并可**修改教师小组评价、参与者的教师评价与建议**。仅允许负责该讨论所在班级的教师访问与修改。**详情与 PATCH 响应均不包含发言内容**（`discussion.utterances` 为 `[]`），发言需单独请求「GET 发言列表」。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET`（详情）、`PATCH`（修改） |
| **路径** | `/api/discussions/teacher/mine/<discussion_id>/` |
| **权限** | 仅**教师**，且仅能访问/修改**自己负责班级**下的该讨论；学生或其它教师返回 403/404 |

**路径参数**：`discussion_id` — 讨论主键（UUID 字符串）

#### GET — 获取详情

响应格式与「学生 · 讨论详情」类似，顶层为 `teacher` 与 `discussion`；**`discussion.utterances` 为 `[]`**。若需发言记录，请再请求 `GET /api/discussions/teacher/mine/<discussion_id>/utterances/`。

```json
{
  "teacher": {
    "teacher_id": "工号",
    "teacher_name": "姓名"
  },
  "discussion": {
    "teacher_avatar_url": "教师头像完整 URL",
    "utterances": [],
    "participants": [
      { "avatar_url": "参与者头像完整 URL", ... }
    ],
    ...
  }
}
```

#### GET 发言列表（懒加载）

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/teacher/mine/<discussion_id>/utterances/` |
| **权限** | 同「讨论详情」，仅负责该讨论所在班级的教师可访问 |

**响应**（200）：`{ "utterances": [ ... ] }`，格式同「学生 · GET 发言列表」。

#### PATCH — 更新评价（仅负责该讨论的教师可成功）

请求体为 JSON，可只传以下其一或同时传：

| 字段                     | 类型   | 说明 |
|--------------------------|--------|------|
| `teacher_group_evaluation` | string | 本场讨论的**教师小组评价** |
| `participants`           | array  | 要更新的**参与者**列表，见下表 |

`participants` 中每项：

| 字段                 | 类型   | 说明 |
|----------------------|--------|------|
| `id`                 | int    | 参与者主键（来自 GET 返回的 `participants[].id`） |
| `teacher_evaluation` | string | 该参与者的教师评价（可选） |
| `teacher_suggestion` | string | 该参与者的教师建议（可选） |

**请求示例**：

```json
{
  "teacher_group_evaluation": "本场小组表现良好，建议下次注意时间分配。"
}
```

或只更新某位参与者的评价/建议：

```json
{
  "participants": [
    {
      "id": 1,
      "teacher_evaluation": "发言积极，逻辑清晰。",
      "teacher_suggestion": "可多引用数据支撑观点。"
    }
  ]
}
```

**响应**：200 时返回与 GET 相同的结构（含更新后的 `discussion`），**`discussion.utterances` 仍为 `[]`**。  
未负责该讨论或参与者 `id` 不属于本场讨论时，对应项会被忽略，不报错。

---

### 2.5 📂 教师 · 所有其他教师相关的讨论

获取当前登录教师**非自己所教班级**下的讨论列表与详情，用于浏览其他教师的讨论（只读，不可修改）。

#### 列表

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/teacher/all/` |
| **权限** | 仅**教师**；非教师返回 `403` |
| **筛选** | Query 参数（可选）：与「列表通用筛选」完全一致 |

**响应说明**：列表项为摘要，`utterances` 恒为 `[]`，`participants` 仅含简要字段。

**响应示例**（200）：

```json
{
  "teacher": {
    "teacher_id": "工号",
    "teacher_name": "姓名"
  },
  "count": 30,
  "total_pages": 3,
  "current_page": 1,
  "page_size": 12,
  "next": "http://...",
  "previous": null,
  "results": [
    {
      "id": "讨论UUID",
      "timestamp": "Unix 时间戳字符串",
      "subject": "讨论主题",
      "group_id": "组别ID",
      "school_class_id": "班级ID",
      "school_class_name": "班级名称（如：一班）",
      "teacher_name": "教师姓名",
      "participant_count": 4,
      "total_utterances": 120,
      "teacher_group_evaluation": "",
      "ai_group_evaluation": "",
      "utterances": [],
      "participants": [...],
      ...
    }
  ]
}
```

#### 详情（只读）与发言懒加载

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/teacher/all/<discussion_id>/` |
| **权限** | 仅**教师**，且仅能查看**非自己所教班级**下的讨论；讨论属于自己所教班级或不存在时返回 `404` |
| **说明** | 只读，**不支持 PATCH**。访问详情时会写入浏览记录。**`discussion.utterances` 为 `[]`**，发言需再请求 `GET /api/discussions/teacher/all/<discussion_id>/utterances/`。 |

**路径参数**：`discussion_id` — 讨论主键（UUID 字符串）

**响应示例**（200）：

```json
{
  "teacher": {
    "teacher_id": "工号",
    "teacher_name": "姓名"
  },
  "discussion": {
    "id": "讨论UUID",
    "teacher_name": "教师姓名",
    "teacher_avatar_url": "教师头像完整 URL",
    "utterances": [],
    "participants": [
      { "avatar_url": "参与者头像完整 URL", ... }
    ],
    ...
  }
}
```

#### GET 发言列表（懒加载）

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/teacher/all/<discussion_id>/utterances/` |
| **权限** | 同「详情」，仅能查看非自己所教班级的该讨论的教师可访问 |

**响应**（200）：`{ "utterances": [ ... ] }`，格式同学生/教师 mine 的发言列表。

---

### 2.6 🕐 浏览历史列表

获取当前登录用户的**浏览记录**列表，按浏览时间倒序。学生与教师均可访问。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/browse-history/` |
| **权限** | 已登录用户 |
| **分页** | `page`（页码，从 1 开始）、`limit`（可选，每页条数 1–100，不传则使用配置的 PAGE_SIZE） |
| **筛选** | 与列表通用筛选一致：`days` / `weeks` / `months`（按**浏览时间**）；`timestamp_after`、`timestamp_before`（Unix 秒，按浏览时间）；`name`（讨论主题、教师姓名/工号、参与人姓名/学号/发言名模糊） |

**响应**：与其它列表接口一致，包含 `count`、`total_pages`、`current_page`、`page_size`、`next`、`previous`、`results`。

**响应示例**（200）：

```json
{
  "count": 30,
  "total_pages": 3,
  "current_page": 1,
  "page_size": 12,
  "next": "http://...",
  "previous": null,
  "results": [
    {
      "browsed_at": "2026-02-28T21:39:28.123456+08:00",
      "username": "T20240001",
      "user_type": "teacher",
      "discussion": {
        "id": "讨论UUID",
        "subject": "讨论主题",
        "timestamp": "Unix 时间戳字符串",
        "group_id": "组别ID",
        "school_class_name": "班级名称（如：一班）",
        "teacher_name": "教师姓名",
        "participant_count": 3,
        "total_utterances": 615,
        "participants": [
          {
            "id": 1,
            "student_id": "学号",
            "student_name": "姓名",
            "speaker_name": "发言名",
            "teacher_evaluation": "",
            "teacher_suggestion": "",
            ...
          }
        ]
      }
    }
  ]
}
```

**说明**：同一用户对同一讨论只保留一条记录（最近一次浏览时间）。访问讨论详情时会自动写入/更新浏览记录。

---

## 3. 📖 通用说明

### ⏳ 关于懒加载

**懒加载**（Lazy Loading）指的是：不在一开始就加载全部数据，而是**按需、分步**加载。

在本项目中，讨论详情页包含大量发言记录（`utterances`），若在「讨论详情」接口里一次性返回完整数据，首屏请求体积大、耗时长，用户会明显感到卡顿。因此对发言数据采用懒加载：

1. **首次请求**：前端只请求「讨论详情」接口，该接口**不返回**发言列表（`discussion.utterances` 恒为 `[]`），只返回基本信息、小组指标、参与者等。首屏可据此快速渲染，用户能尽快看到页面主体。
2. **按需请求**：当需要展示发言内容时，前端再单独请求 `GET .../<discussion_id>/utterances/`，获取该场讨论的发言列表，与已有详情数据合并后渲染发言区域。

这样首屏只需等待较小的详情响应，发言在后台另行加载，从而减轻首屏耗时、提升体验。文档中标注「懒加载」的接口即用于这类按需拉取发言数据的请求。

### 🗄️ 关于 Redis 缓存

为减轻数据库压力，以下**讨论相关**的 GET 接口使用 **Redis** 作为响应缓存（需部署 Redis 并配置 `settings.CACHES`，依赖 `django-redis`）：

| 类型     | 接口示例 | 缓存 TTL |
|----------|----------|----------|
| 列表     | 学生/教师 mine/教师 all 讨论列表 | 2 分钟 |
| 详情     | 学生/教师 mine/教师 all 讨论详情 | 5 分钟 |
| 发言列表 | `.../<id>/utterances/`（三种角色） | 5 分钟 |
| 浏览历史 | `/api/discussions/browse-history/` | 2 分钟 |

**行为**：请求时先根据用户、分页与筛选参数计算 cache key，若 Redis 命中则直接返回缓存中的 JSON；未命中则查询 MySQL，将结果序列化后写入 Redis，再返回。认证、用户信息、头像等接口**不使用** Redis。

**失效**：教师通过 **PATCH** 成功更新某条讨论（如评价、建议）后，该讨论对应的详情与发言缓存会被删除，下次 GET 该讨论或该讨论的 utterances 时会重新查库并回填缓存，保证数据一致。

### 🔢 什么是 N+1 查询

**N+1 查询**（N+1 Query）是一种常见的性能问题：先执行 **1 次**查询得到一批主对象（例如 10 条讨论），再在循环里针对**每一条**主对象去查关联数据，就会再执行 **N 次**查询（例如 10 次查参与者、10 次查教师），总共 **1 + N 次**数据库往返。

**举例**：列表返回 12 条讨论，若每条讨论都现场去查「教师」「班级」「参与者」「参与者头像」：

- 1 次：查 12 条讨论  
- 12 次：每条讨论查一次教师、班级  
- 12 次：每条讨论查一次参与者列表  
- 参与者共 48 人时，再 48 次查头像  

总查询次数会非常多，接口变慢、数据库压力大。

**本项目的应对**：在「项目查询优化总结」里通过 **ORM 预取**（`select_related` / `prefetch_related`）一次性把教师、班级、参与者、发言等都查好，以及通过 **头像批量查** 在序列化前批量解析头像，避免在循环里逐条访问关联，从而消除 N+1。

### ⚡ 项目查询优化总结

本项目在讨论相关接口上做了以下查询与响应优化，以减轻数据库压力、缩短首屏时间并控制单次响应体积：

| 优化项 | 说明 |
|--------|------|
| **列表摘要** | 讨论列表接口只返回摘要：每条讨论的 `utterances` 恒为 `[]`，`participants` 仅含 `id`、`speaker_name`、`group_inner_id`、`student_id`、`student_name`、`avatar_url` 等简要字段，避免单次返回大量发言与完整参与者信息。 |
| **详情懒加载** | 讨论详情接口不包含发言（`discussion.utterances` 恒为 `[]`），首屏只拉取详情与参与者；发言通过单独接口 `GET .../<discussion_id>/utterances/` 按需请求，减小首包体积与首屏耗时。 |
| **ORM 预取** | 列表与详情查询使用 `select_related('teacher', 'school_class')`、`prefetch_related(Prefetch('participant_set', ...))` 等，一次性加载关联的教师、班级、参与者及学生，避免 N+1 查询。发言列表使用 `prefetch_related(Prefetch('utterance_set', ...))` 按序加载发言。 |
| **头像批量查** | 通过 `build_avatar_cache_for_discussions` 在序列化前按当前页讨论与参与者批量解析头像 URL，序列化时从缓存读取，避免每条讨论或每个参与者单独查头像导致的 N+1。 |
| **Redis 缓存** | 讨论列表、详情、发言列表、浏览历史等 GET 接口先查 Redis，命中则直接返回缓存 JSON；未命中再查 MySQL 并回写缓存（列表/浏览 2 分钟，详情/发言 5 分钟）。教师 PATCH 讨论成功后清除该讨论的详情与发言缓存，保证读到的数据与库一致。 |

以上措施共同作用：**减少单次查询次数与返回体积**（摘要 + 懒加载）、**减少重复查询**（ORM 预取 + 头像缓存）、**减少对数据库的访问**（Redis 缓存），仅对「重量级」的读接口做缓存，写接口与轻量接口保持直连数据库。

---

- **数据格式**：请求与响应均为 JSON，请求头需带 `Content-Type: application/json`。
- **分页**：列表接口（学生/教师讨论列表）使用 `PageNumberPagination`，每页条数由配置决定（如 12），可通过 `page` 请求下一页。
- **错误响应**：常见为 `401`（未认证）、`403`（无权限）、`404`（资源不存在），响应体通常含 `detail` 字段说明原因。
- **讨论详情懒加载**：所有讨论**详情**接口（学生 mine、教师 mine、教师 all）首包均**不包含发言**，`discussion.utterances` 恒为 `[]`。前端应先请求详情渲染首屏，再请求对应路径下的 `.../<discussion_id>/utterances/` 获取发言列表并合并展示（参见上文「关于懒加载」）。
- **讨论对象字段**：包含 `id`, `timestamp`, `subject`, `group_id`, `school_class_id`, `school_class_name`, `teacher_name`, `teacher_id`，`teacher_avatar_url`（详情中教师头像完整 URL），`participant_count`, `total_utterances`，小组指标（`group_CDI`, `group_IDI` 等），`ai_group_evaluation`, `teacher_group_evaluation`。**列表**中每条讨论的 `utterances` 为 `[]`，`participants` 仅含简要字段；**详情**中 `utterances` 亦为 `[]`（发言由 `.../utterances/` 接口单独返回），`participants` 为完整列表。
- **参与者对象字段**：详情中为完整字段（含 `avatar_url`、个人指标、评语等）；列表中仅为 `id`, `speaker_name`, `group_inner_id`, `student_id`, `student_name`, `avatar_url`。

---

*文档随项目代码更新，如有不一致以实际接口行为为准。*
