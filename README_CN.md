<p align="center">
  <img src="https://img.shields.io/badge/Django-6.0-092E20?style=for-the-badge&logo=django&logoColor=white" alt="Django"/>
  <img src="https://img.shields.io/badge/DRF-3.16-9B59B6?style=for-the-badge" alt="DRF"/>
  <img src="https://img.shields.io/badge/Vue-3-42b883?style=for-the-badge&logo=vue.js&logoColor=white" alt="Vue"/>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/MySQL-PyMySQL-4479A1?style=for-the-badge&logo=mysql&logoColor=white" alt="MySQL"/>
</p>

<h1 align="center">🎓 LLM Review</h1>
<p align="center">
  <strong>基于 LLM 的课堂讨论自动评价系统</strong>
</p>
<p align="center">
  T-SEDA 编码 · 认知指标 · AI 与教师评语 · 学生/教师端
</p>

<p align="center">
  <sub>English: <a href="README.md">README.md</a></sub>
</p>

---

## 目录

- [项目简介](#-项目简介)
- [功能概览](#-功能概览)
- [流水线](#-流水线)
- [技术栈](#-技术栈)
- [项目结构](#-项目结构)
- [快速开始](#-快速开始)
- [API 一览](#-api-一览)
- [T-SEDA 与指标](#-t-seda-与指标)
- [许可与说明](#-许可与说明)

---

## ✨ 项目简介

**LLM Review** 是课堂讨论评价系统。对小组讨论音频运行 **LLM 驱动流水线**：转写 → 精修 → T-SEDA 标注 → 计算指标 → 生成 **AI 评价**。学生可查看自己的讨论与反馈，教师可管理评价并浏览其他班级。所有指标（CDI、IDI、MDI、KCI、CCI、BE、熵）及 T-SEDA 参考文档均内置。

---

## 🚀 功能概览

### 讨论与角色

| 角色 | 说明 |
|------|------|
| **学生** | 「我参与的讨论」列表与详情；小组/个人认知指标与行为分布图；AI 与教师评语；T-SEDA 参考文档。 |
| **教师** | 管理所教班级讨论；编辑小组及每位参与者的评价/建议；浏览其他教师班级讨论（只读）；浏览历史。 |
| **系统** | JWT 认证、头像、分页与筛选；双纵轴（比例 + 熵）柱状图；发言时间轴与语速可视化。 |

### 流水线（核心自动化）

- **创建任务**：选择班级、参与人、科目；上传讨论音频（WAV）。
- **运行流水线**：五步顺序执行（转写 → 精修 → 标注 → 指标 → 评价）。支持 **流式**（逐步查看结果）或 **批处理**；可选 **深层流水线**（仅转写 + 精修 + 标注，无指标/评价）。
- **确认并写入**：流水线成功后填写讨论 ID/时间/科目并 **确认**，将结果写入讨论表；随后清理任务音频与中间结果。
- **外部服务**：转写与 T-SEDA 标注调用外部 API；精修与评价使用可配置 LLM（如 OpenAI 兼容）。可选基于 LLM 的句合并与联网精修。

---

## 🔄 流水线

流水线是核心自动化：一个任务按顺序执行五步。每步有运行记录与输出，下一步消费上一步输出。

| 步骤 | 名称 | 说明 |
|------|------|------|
| **1** | **转写** | 语音转文字（可选说话人分离）。支持流式或批处理；深层流水线使用实时转写。 |
| **2** | **精修** | 将碎片合并为完整句子（规则或 LLM），顺滑表述。可选联网纠错。 |
| **3** | **标注** | T-SEDA 编码：为每条发言分配对话编码（E, B, IB, CH, IRE, R, CA, C, RD, G）及理由。 |
| **4** | **指标** | 计算每人及小组指标：CDI、IDI、MDI、KCI、CCI、BE、熵、行为计数（fR, fCH, fB, …）。 |
| **5** | **评价** | LLM 生成小组评价及每人评价/建议。 |

五步全部成功后，用户 **确认并写入讨论**：创建/更新讨论与参与者记录，随后清理任务音频与中间数据（文件删除在 `on_commit` 后执行）。

---

## 🛠 技术栈

<table>
<tr>
<td width="50%">

**后端**

- [Django](https://www.djangoproject.com/) 6.0
- [Django REST Framework](https://www.django-rest-framework.org/) 3.16
- [Djoser](https://github.com/sunscrapers/djoser)（JWT 认证）
- [python-dotenv](https://github.com/theskumar/python-dotenv)
- [LangChain](https://www.langchain.com/)（LLM 合并/精修）
- [Requests](https://requests.readthedocs.io/) / [WebSockets](https://websockets.readthedocs.io/)

</td>
<td width="50%">

**前端**

- [Vue](https://vuejs.org/) 3
- [Vue Router](https://router.vuejs.org/) 4
- [Vuex](https://vuex.vuejs.org/) 4
- [Chart.js](https://www.chartjs.org/) 4
- [Axios](https://axios-http.com/)
- [Tailwind CSS](https://tailwindcss.com/)

</td>
</tr>
<tr>
<td width="50%">

**数据与存储**

- [MySQL](https://www.mysql.com/)（[PyMySQL](https://pymysql.readthedocs.io/)）
- [Redis](https://redis.io/)（django-redis，可选缓存）
- Django `FileField` 存任务音频（写入讨论后清理）

</td>
<td width="50%">

**流水线 / 模型**

- 外部 ASR 与说话人分离（可配置端点）
- [pyannote.audio](https://github.com/pyannote/pyannote-audio)（可选，说话人分离）
- [PyTorch](https://pytorch.org/) / torchaudio（可选，深层流水线）
- OpenAI 兼容 LLM API（精修、标注、评价、句合并）

</td>
</tr>
</table>

---

## 📁 项目结构

```
django_hmxy/
├── README.md
├── README_CN.md
├── requirements.txt
├── frontend/                        # Vue 3 单页应用
│   ├── src/
│   │   ├── views/                   # 讨论列表/详情、流水线列表/详情、实时页
│   │   ├── components/
│   │   └── router/
│   └── package.json
├── llm_review_disscusion/           # Django 项目
│   ├── llm_review_disscusion/       # 配置、URL
│   ├── accounts/                    # 用户、JWT、头像
│   ├── discussions/                 # 讨论 API、浏览历史
│   ├── school/                      # 班级、学生、教师
│   ├── pipeline/                    # 流水线应用
│   │   ├── models.py                # PipelineTask、PipelineStepRun、chunks、metrics、eval
│   │   ├── runner.py                # 浅层流水线（步骤 1–5）
│   │   ├── deep_runner.py           # 深层流水线（流式转写 + 精修 + 标注）
│   │   ├── discussion.py            # 校验并写入讨论、清理
│   │   ├── views.py                 # 任务 CRUD、运行、确认写入讨论
│   │   └── sentence_merge_llm.py    # LLM 句合并
│   ├── config/                      # config.env、API 密钥
│   ├── templates/                   # 管理后台 / 管理 UI
│   └── media/
└── data/                            # 可选数据 / SQL
```

---

## ⚡ 快速开始

### 1. 环境

```bash
# Python 3.10+
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 环境变量

在 `llm_review_disscusion/config/` 下创建 `config.env`：

```env
DB_NAME=your_db
DB_USER=your_user
DB_PASSWORD=your_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

### 3. 数据库

```bash
cd llm_review_disscusion
python manage.py migrate
```

### 4. 启动后端

```bash
cd llm_review_disscusion
python manage.py runserver
```

→ 后端：`http://127.0.0.1:8000/`。使用学生/教师 ID 登录（需在 `school` / `accounts` 中已存在）。

### 5. 启动前端

```bash
cd frontend
npm install
npm run serve
```

→ 前端开发服务（按配置代理到后端 API）。

---

## 📡 API 一览

| 分类 | 方法 | 路径 | 说明 |
|------|------|------|------|
| **认证** | POST | `/api/jwt/create/` | 获取 JWT |
| **认证** | GET | `/api/users/me/` | 当前用户 |
| **认证** | POST | `/api/users/me/avatar/` | 上传头像 |
| **讨论** | GET | `/api/discussions/student/mine/` | 学生：我参与的讨论 |
| **讨论** | GET | `/api/discussions/student/mine/<id>/` | 学生：讨论详情 |
| **讨论** | GET | `/api/discussions/teacher/mine/` | 教师：所教班级讨论 |
| **讨论** | GET / PATCH | `/api/discussions/teacher/mine/<id>/` | 教师：详情与编辑评价 |
| **讨论** | GET | `/api/discussions/teacher/all/` | 教师：其他班级 |
| **讨论** | GET | `/api/discussions/browse-history/` | 浏览历史 |
| **流水线** | GET / POST | `/api/pipeline/tasks/` | 列表 / 创建任务 |
| **流水线** | GET / PATCH | `/api/pipeline/tasks/<id>/` | 任务详情 / 更新 |
| **流水线** | POST | `/api/pipeline/tasks/<id>/confirm-discussion/` | 确认并写入讨论 |

完整 API 说明见 `llm_review_disscusion/docs/all_api.md`（或仓库内 `all_api.md`）。

---

## 📚 T-SEDA 与指标

内置 **T-SEDA**（Teacher Scheme for Educational Dialogue Analysis）参考：10 类对话编码（**E, B, IB, CH, IRE, R, CA, C, RD, G**）及：

- **认知与参与**：CDI、IDI、MDI、KCI、CCI、BE  
- **信息熵**：每人熵、小组熵、归一化熵  
- **行为计数**：fR、fCH、fB、fCA、fIRE、fIB、fRD、fC、fE、fG  

讨论详情页使用 **双纵轴（比例 + 熵）柱状图** 展示上述指标。

---

## 📄 许可与说明

- 文档与代码随项目更新，行为以当前 API 与界面为准。
- **生产环境**：请设置强 `SECRET_KEY`、关闭 `DEBUG` 并配置 `ALLOWED_HOSTS` 等安全选项。

---

<p align="center">
  <sub>Built with Django · Vue · T-SEDA · Chart.js</sub>
</p>
