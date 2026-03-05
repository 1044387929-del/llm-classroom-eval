<p align="center">
  <img src="https://img.shields.io/badge/Django-6.0-092E20?style=for-the-badge&logo=django&logoColor=white" alt="Django"/>
  <img src="https://img.shields.io/badge/DRF-3.16-9B59B6?style=for-the-badge" alt="DRF"/>
  <img src="https://img.shields.io/badge/JWT-Djoser-000000?style=for-the-badge" alt="JWT"/>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
</p>

<h1 align="center">🎓 LLM Review · 课堂讨论评价系统</h1>
<p align="center">
  <strong>基于 T-SEDA 的课堂讨论自动分析与多角色协同评价</strong>
</p>
<p align="center">
  学生查看参与讨论 · 教师点评与跨班浏览 · 认知指标与熵可视化
</p>

---

## ✨ 项目简介

本系统面向**课堂小组讨论**场景：对讨论话语进行 **T-SEDA**（Teacher Scheme for Educational Dialogue Analysis）编码与指标计算，支持**学生**查看自己参与的讨论与 AI/教师评语，**教师**管理所教班级讨论、撰写评价，并可浏览其他班级讨论（只读）。指标包含认知深度（CDI）、探究驱动（IDI）、元认知（MDI）、知识联系（KCI）、协作建构（CCI）、基础表达（BE）及**信息熵**等，并提供多维度图表与参考文档。

---

## 🚀 功能概览

| 角色 | 能力 |
|------|------|
| **学生** | 登录后查看「我参与的讨论」列表与详情，查看小组/个人认知指标、行为分布图、AI 与教师评语，查阅 T-SEDA 参考文档 |
| **教师** | 查看所教班级讨论列表与详情，编辑小组评价与每位参与者的教师评价/建议；浏览**其他教师**所教班级的讨论（只读）；浏览历史记录 |
| **系统** | JWT 认证、头像上传、分页与时间/姓名筛选、讨论详情内双纵轴「比例 + 熵」柱状图、发言时间轴与语速等可视化 |

---

## 🛠 技术栈

- **后端**: Django 6.0 + Django REST Framework + Djoser（JWT）
- **数据**: MySQL（PyMySQL），与既有 `hmxy_db` 讨论表结构对接
- **前端**: 服务端渲染模板 + 原生 JS，Chart.js 图表
- **配置**: python-dotenv（`config/config.env`）

---

## 📁 项目结构（核心）

```
django_hmxy/
├── README.md
├── requirements.txt
├── llm_review_disscusion/          # 主应用目录
│   ├── llm_review_disscusion/      # 项目配置
│   │   ├── settings.py
│   │   └── urls.py
│   ├── accounts/                   # 用户、登录、头像
│   ├── discussions/                # 讨论 API、浏览历史
│   ├── school/                     # 班级、学生、教师、任课
│   ├── templates/                  # 讨论详情、列表、参考文档等
│   ├── static/                     # CSS、JS、图片
│   ├── config/                     # config.env, qwen.env 等
│   ├── all_api.md                  # 后端 API 文档
│   └── media/avatars/              # 用户上传头像
└── data/                           # 数据与 SQL 等
```

---

## ⚡ 快速开始

### 1. 环境与依赖

```bash
# 建议 Python 3.10+
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 环境变量

在 `llm_review_disscusion/config/` 下创建或编辑 `config.env`，配置数据库等，例如：

```env
DB_NAME=your_db
DB_USER=your_user
DB_PASSWORD=your_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

### 3. 数据库与迁移

```bash
cd llm_review_disscusion
python manage.py migrate
# 如需加载学校/班级/用户等初始数据，可执行自定义命令或 SQL
```

### 4. 运行

```bash
python manage.py runserver
```

访问 `http://127.0.0.1:8000/`，使用学号/工号与密码登录（需与 `school`、`accounts` 中数据一致）。

---

## 📡 API 一览

| 类型 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 认证 | POST | `/api/jwt/create/` | 获取 JWT |
| 认证 | GET | `/api/users/me/` | 当前用户（含头像、班级等） |
| 认证 | POST | `/api/users/me/avatar/` | 上传头像 |
| 讨论 | GET | `/api/discussions/student/mine/` | 学生 · 我参与的讨论列表 |
| 讨论 | GET | `/api/discussions/student/mine/<id>/` | 学生 · 讨论详情 |
| 讨论 | GET | `/api/discussions/teacher/mine/` | 教师 · 所教班级讨论列表 |
| 讨论 | GET/PATCH | `/api/discussions/teacher/mine/<id>/` | 教师 · 详情与编辑评价 |
| 讨论 | GET | `/api/discussions/teacher/all/` | 教师 · 其他班级讨论列表 |
| 讨论 | GET | `/api/discussions/teacher/all/<id>/` | 教师 · 其他班级讨论详情（只读） |
| 讨论 | GET | `/api/discussions/browse-history/` | 浏览历史 |

完整说明见 **[llm_review_disscusion/all_api.md](llm_review_disscusion/all_api.md)**。

---

## 📚 参考文档与指标

系统内嵌 **T-SEDA** 参考文档，说明 10 类对话编码（E, B, IB, CH, IRE, R, CA, C, RD, G）及下列指标含义与计算方式：

- **认知与参与**: CDI、IDI、MDI、KCI、CCI、BE  
- **信息熵**: 个体熵、小组熵、归一化熵  
- **行为分布**: fR, fCH, fB, fCA, fIRE, fIB, fRD, fC, fE, fG  

讨论详情页提供**比例与熵双纵轴柱状图**，便于同时观察比例类指标与熵的绝对值。

---

## 📄 许可与说明

- 文档与代码随项目更新，具体行为以实际接口与界面为准。
- 生产部署前请修改 `SECRET_KEY`、关闭 `DEBUG` 并配置 `ALLOWED_HOSTS` 等。

---

<p align="center">
  <sub>Built with Django · T-SEDA · Chart.js</sub>
</p>


<>