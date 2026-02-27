# 后端 API 接口说明

> 本文档描述当前项目中与业务相关的后端 API，不含 Django 管理端与静态页面路由。  
> **Base URL**：以站点根路径为准，如 `https://your-domain.com`，接口前缀为 `/api/` 或 `/api/discussions/`。

---

## 目录

1. [认证方式](#1-认证方式)
2. [讨论相关 API](#2-讨论相关-api)
   - [学生 · 我参与的讨论列表](#21-学生--我参与的讨论列表)
   - [学生 · 讨论详情](#22-学生--讨论详情)
   - [教师 · 自己相关的讨论列表](#23-教师--自己相关的讨论列表)
   - [教师 · 讨论详情与修改评价](#24-教师--讨论详情与修改评价)
3. [通用说明](#3-通用说明)

---

## 1. 认证方式

接口使用 **JWT** 认证（项目集成 Djoser），前端需先调用登录接口获取 token，再在请求头中携带。

| 用途     | 路径（示例）     | 说明 |
|----------|------------------|------|
| 获取 token | `POST /api/jwt/create/` | 请求体：`username`, `password`；返回 `access`, `refresh` |
| 刷新 token | `POST /api/jwt/refresh/` | 请求体：`refresh`；返回新的 `access` |
| 当前用户   | `GET /api/users/me/`     | 需在 Header 中带 `Authorization: JWT <access>` |

**讨论相关接口**均要求已登录，并在请求头中携带：

```http
Authorization: JWT <access_token>
Content-Type: application/json
```

未携带或 token 无效时返回 `401`；身份与资源不匹配时返回 `403` 或 `404`。

---

## 2. 讨论相关 API

所有讨论接口前缀为：**`/api/discussions/`**。

---

### 2.1 学生 · 我参与的讨论列表

获取当前登录学生**参与过的讨论**分页列表。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/student/mine/` |
| **权限** | 仅**学生**（按学号识别）；非学生返回 `403` |
| **筛选** | Query 参数（可选）：见下方「列表通用筛选」 |

**列表通用筛选**（学生列表与教师列表均支持）：

| 参数     | 类型 | 说明 |
|----------|------|------|
| `page`   | int  | 页码，从 1 开始 |
| `days`   | int  | 只保留最近 N 天内的讨论（与 weeks/months 三选一） |
| `weeks`  | int  | 只保留最近 N 周内的讨论 |
| `months` | int  | 只保留最近 N 个月内的讨论（按 30 天/月） |
| `limit`  | int  | 最多返回条数（在时间筛选之后再截断） |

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
      "teacher_name": "教师姓名",
      "participant_count": 4,
      "total_utterances": 120,
      "teacher_group_evaluation": "",
      "ai_group_evaluation": "",
      "utterances": [...],
      "participants": [
        {
          "id": 1,
          "student_id": "学号",
          "student_name": "姓名",
          "teacher_evaluation": "",
          "teacher_suggestion": "",
          ...
        }
      ],
      ...
    }
  ]
}
```

无参与记录时仍返回 200，`results` 为空数组，`count` 为 0。

---

### 2.2 学生 · 讨论详情

获取**某一场**讨论的完整详情（当前学生必须参与过该讨论）。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/student/mine/<discussion_id>/` |
| **权限** | 仅**学生**，且仅能查看**自己参与过的**讨论；未参与或非学生返回 403/404 |

**路径参数**：

| 参数             | 说明     |
|------------------|----------|
| `discussion_id`  | 讨论主键（UUID 字符串） |

**响应示例**（200）：

```json
{
  "student": {
    "student_id": "学号",
    "student_name": "姓名"
  },
  "discussion": {
    "id": "讨论UUID",
    "timestamp": "...",
    "subject": "讨论主题",
    "teacher_name": "教师姓名",
    "participant_count": 4,
    "total_utterances": 120,
    "teacher_group_evaluation": "教师小组评价内容",
    "ai_group_evaluation": "AI 小组评价",
    "utterances": [...],
    "participants": [
      {
        "id": 1,
        "student_id": "学号",
        "student_name": "姓名",
        "teacher_evaluation": "教师评价",
        "teacher_suggestion": "教师建议",
        ...
      }
    ],
    ...
  }
}
```

---

### 2.3 教师 · 自己相关的讨论列表

获取当前登录教师**所教班级**下的所有讨论分页列表。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET` |
| **路径** | `/api/discussions/teacher/mine/` |
| **权限** | 仅**教师**（按工号识别）；非教师返回 `403` |
| **筛选** | Query 参数（可选）：与「列表通用筛选」一致（`page`, `days`, `weeks`, `months`, `limit`） |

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
      "subject": "讨论主题",
      "teacher_name": "教师姓名",
      "teacher_group_evaluation": "",
      "participants": [...],
      ...
    }
  ]
}
```

教师未关联任何班级时仍返回 200，`results` 为空数组。

---

### 2.4 教师 · 讨论详情与修改评价

获取某场讨论的完整详情，并可**修改教师小组评价、参与者的教师评价与建议**。仅允许负责该讨论所在班级的教师访问与修改。

| 项目     | 说明 |
|----------|------|
| **方法** | `GET`（详情）、`PATCH`（修改） |
| **路径** | `/api/discussions/teacher/mine/<discussion_id>/` |
| **权限** | 仅**教师**，且仅能访问/修改**自己负责班级**下的该讨论；学生或其它教师返回 403/404 |

**路径参数**：

| 参数             | 说明     |
|------------------|----------|
| `discussion_id`  | 讨论主键（UUID 字符串） |

#### GET — 获取详情

响应格式与「学生 · 讨论详情」类似，顶层为 `teacher` 与 `discussion`：

```json
{
  "teacher": {
    "teacher_id": "工号",
    "teacher_name": "姓名"
  },
  "discussion": { ... }
}
```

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

**响应**：200 时返回与 GET 相同的结构（含更新后的 `discussion`）。  
未负责该讨论或参与者 `id` 不属于本场讨论时，对应项会被忽略，不报错。

---

## 3. 通用说明

- **数据格式**：请求与响应均为 JSON，请求头需带 `Content-Type: application/json`。
- **分页**：列表接口使用 `PageNumberPagination`，每页条数由配置决定（如 12），可通过 `page` 请求下一页。
- **错误响应**：常见为 `401`（未认证）、`403`（无权限）、`404`（资源不存在），响应体通常含 `detail` 字段说明原因。
- **讨论与参与者字段**：讨论对象包含小组指标、AI/教师小组评价、发言列表、参与者列表等；参与者对象包含个人指标、学号/姓名、AI/教师评价与建议等，具体以实际返回为准。

---

*文档随项目代码更新，如有不一致以实际接口行为为准。*
