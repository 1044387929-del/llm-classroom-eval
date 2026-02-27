# 模板说明 (Templates)

本目录为 Django 项目的前端模板，按功能与继承关系说明如下。

---

## 基础布局

| 文件 | 说明 |
|------|------|
| **base.html** | 全站基础模板。包含 `<head>`、顶部导航、主内容区 `{% block content %}`、页脚、参考文档浮动按钮与侧边抽屉、公共 CSS/JS。其他需带头尾的页面一般继承它。 |
| **includes/header.html** | 顶部导航片段：站点名、首页、退出登录、当前用户信息。被 `base.html` 引入。 |
| **includes/footer.html** | 页脚片段：版权归属。被 `base.html` 引入。 |

---

## 登录与首页

| 文件 | 说明 |
|------|------|
| **login.html** | 登录页。学号/工号 + 密码，提交后调用 JWT 接口获取 token，写入 localStorage 并跳转首页。不继承 base。 |
| **home.html** | 登录后首页。根据身份（学生/教师）展示不同入口：学生为「我参与的讨论」「参考文档」等；教师为「自己相关的讨论」「所有讨论」「搜索讨论」「参考文档」等。继承 `base.html`。 |

---

## 讨论列表（学生 / 教师共用结构）

| 文件 | 说明 |
|------|------|
| **base_my_discussions.html** | 「我的讨论」列表的公共基板。继承 `base.html`，包含：筛选栏（全部、最近7天、最近2周等）、列表容器、分页、以及统一加载/筛选/分页的 JS（通过 `window.DISCUSSIONS_CONFIG` 区分学生/教师接口）。学生页和教师页均继承此模板。 |
| **includes/discussions_filter_bar.html** | 讨论列表筛选栏片段：全部、最近7天、最近2周、最近1个月、最近半年、最近5次、最近10次。被 `base_my_discussions.html` 引入。 |
| **my_discussions.html** | 学生端「我参与的讨论」列表页。继承 `base_my_discussions.html`，仅配置 `DISCUSSIONS_CONFIG`（学生 API、文案）和标题「我参与的讨论」。 |
| **teacher_my_discussions.html** | 教师端「自己相关的讨论」列表页。继承 `base_my_discussions.html`，仅配置 `DISCUSSIONS_CONFIG`（教师 API、文案）和标题「自己相关的讨论」。 |

---

## 讨论详情与教师其他页面

| 文件 | 说明 |
|------|------|
| **discussion_detail.html** | 单场讨论详情页。学生/教师共用该模板，通过 `api_segment` 等区分接口与返回列表链接。展示讨论基本信息、小组表现、参与者与发言、AI/教师评语、图表等，支持折叠与筛选（学生：只看我的；教师：勾选参与者）。继承 `base.html`。 |
| **teacher_all_discussions.html** | 教师端「所有讨论的基本信息」占位页。目前仅说明将展示全部讨论列表，后端待实现。继承 `base.html`。 |
| **teacher_search_discussions.html** | 教师端「按条件搜索讨论」占位页。说明将提供按时间、班级、关键词等搜索，后端待实现。继承 `base.html`。 |

---

## 个人与文档

| 文件 | 说明 |
|------|------|
| **profile.html** | 用户基本信息页。展示姓名、学号/工号、身份、班级、组号、任课教师、邮箱、加入时间等，由前端根据 JWT 请求 `/api/users/me/` 等接口拉取并渲染。继承 `base.html`。 |
| **reference_docs.html** | 参考文档独立页（T-SEDA 课堂讨论评价说明与指标）。引入 `includes/reference_docs_content.html` 作为正文。继承 `base.html`。 |
| **includes/reference_docs_content.html** | 参考文档正文片段（Markdown/HTML 内容）。被 `reference_docs.html` 与 base 中参考文档抽屉共同使用，不单独成页。 |

---

## 继承关系简图

```
base.html
├── login.html（不继承）
├── home.html
├── profile.html
├── reference_docs.html  → includes/reference_docs_content.html
├── discussion_detail.html
├── teacher_all_discussions.html
├── teacher_search_discussions.html
└── base_my_discussions.html  → includes/discussions_filter_bar.html
    ├── my_discussions.html（学生）
    └── teacher_my_discussions.html（教师）
```
