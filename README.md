<p align="center">
  <img src="https://img.shields.io/badge/Django-6.0-092E20?style=for-the-badge&logo=django&logoColor=white" alt="Django"/>
  <img src="https://img.shields.io/badge/DRF-3.16-9B59B6?style=for-the-badge" alt="DRF"/>
  <img src="https://img.shields.io/badge/Vue-3-42b883?style=for-the-badge&logo=vue.js&logoColor=white" alt="Vue"/>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/MySQL-PyMySQL-4479A1?style=for-the-badge&logo=mysql&logoColor=white" alt="MySQL"/>
</p>

<h1 align="center">🎓 LLM Review</h1>
<p align="center">
  <strong>LLM-powered automated evaluation of classroom discussions</strong>
</p>
<p align="center">
  T-SEDA coding · Cognitive metrics · AI & teacher feedback · Student & teacher portals
</p>

---

## Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Pipeline](#-pipeline)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Quick Start](#-quick-start)
- [API Overview](#-api-overview)
- [T-SEDA & Metrics](#-t-seda--metrics)
- [License & Notes](#-license--notes)

---

## ✨ Overview

**LLM Review** is a classroom discussion evaluation system. It runs an **LLM-driven pipeline** on group discussion audio: transcribe → refine → T-SEDA label → compute metrics → generate **AI evaluations**. Students see their discussions and feedback; teachers manage evaluations and browse other classes. All metrics (CDI, IDI, MDI, KCI, CCI, BE, entropy) and T-SEDA reference docs are built in.

---

## 🚀 Features

### Discussion & roles

| Role | Description |
|------|-------------|
| **Students** | “My discussions” list and detail; group/individual cognitive metrics and behavior charts; AI and teacher feedback; T-SEDA reference docs. |
| **Teachers** | Manage their classes’ discussions; edit group and per-participant evaluations/suggestions; browse other teachers’ class discussions (read-only); browse history. |
| **System** | JWT auth, avatars, pagination and filters; dual-axis (ratio + entropy) bar charts; utterance timeline and speech-rate visualizations. |

### Pipeline (main automation)

- **Create task**: Choose class, participants, subject; upload discussion audio (WAV).
- **Run pipeline**: Five steps run in sequence (transcribe → refine → label → metrics → evaluation). Supports **streaming** (see results step-by-step) or **batch**; optional **deep pipeline** (transcribe + refine + label only, no metrics/eval).
- **Confirm & write**: When the pipeline succeeds, fill in discussion ID/time/subject and **confirm** to write results into the discussion tables; audio and intermediate artifacts are then cleaned up.
- **External services**: Transcription and T-SEDA labeling call external APIs; refinement and evaluation use configurable LLM (e.g. OpenAI-compatible). Optional LLM-based sentence merging and web-backed refinement.

---

## 🔄 Pipeline

The pipeline is the core automation: one task runs five steps in order. Each step has a run record and output; the next step consumes the previous step’s output.

| Step | Name | Description |
|------|------|-------------|
| **1** | **Transcribe** | Speech-to-text (and optional speaker diarization). Supports streaming or batch; deep pipeline uses real-time transcription. |
| **2** | **Refine** | Merge fragments into full sentences (rule-based or LLM), normalize wording. Optional web search–backed correction. |
| **3** | **Label** | T-SEDA coding: assign dialogue codes (E, B, IB, CH, IRE, R, CA, C, RD, G) and reasons to each utterance. |
| **4** | **Metrics** | Compute per-participant and group metrics: CDI, IDI, MDI, KCI, CCI, BE, entropy, behavior counts (fR, fCH, fB, …). |
| **5** | **Evaluation** | LLM-generated group evaluation and per-participant evaluation/suggestion. |

After all steps succeed, the user **confirms and writes to discussion**: discussion and participant records are created/updated, then task audio and intermediate data are cleaned (with file deletion deferred to `on_commit`).

---

## 🛠 Tech Stack

<table>
<tr>
<td width="50%">

**Backend**

- [Django](https://www.djangoproject.com/) 6.0
- [Django REST Framework](https://www.django-rest-framework.org/) 3.16
- [Djoser](https://github.com/sunscrapers/djoser) (JWT auth)
- [python-dotenv](https://github.com/theskumar/python-dotenv)
- [LangChain](https://www.langchain.com/) (LLM merge / refinement)
- [Requests](https://requests.readthedocs.io/) / [WebSockets](https://websockets.readthedocs.io/)

</td>
<td width="50%">

**Frontend**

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

**Data & storage**

- [MySQL](https://www.mysql.com/) (via [PyMySQL](https://pymysql.readthedocs.io/))
- [Redis](https://redis.io/) (django-redis, optional cache)
- Django `FileField` for task audio (cleaned after write)

</td>
<td width="50%">

**Pipeline / ML**

- External ASR & diarization (configurable endpoints)
- [pyannote.audio](https://github.com/pyannote/pyannote-audio) (optional, diarization)
- [PyTorch](https://pytorch.org/) / torchaudio (optional, deep pipeline)
- OpenAI-compatible LLM APIs (refine, label, evaluation, sentence merge)

</td>
</tr>
</table>

---

## 📁 Project Structure

```
django_hmxy/
├── README.md
├── requirements.txt
├── frontend/                        # Vue 3 SPA
│   ├── src/
│   │   ├── views/                   # Discussion list/detail, pipeline list/detail, live
│   │   ├── components/
│   │   └── router/
│   └── package.json
├── llm_review_disscusion/           # Django project
│   ├── llm_review_disscusion/       # Settings, URLs
│   ├── accounts/                    # Users, JWT, avatars
│   ├── discussions/                 # Discussion API, browse history
│   ├── school/                      # Classes, students, teachers
│   ├── pipeline/                    # Pipeline app
│   │   ├── models.py                # PipelineTask, PipelineStepRun, chunks, metrics, eval
│   │   ├── runner.py                # Shallow pipeline (steps 1–5)
│   │   ├── deep_runner.py           # Deep pipeline (streaming transcribe + refine + label)
│   │   ├── discussion.py            # Validate & write to discussion, cleanup
│   │   ├── views.py                 # Task CRUD, run, confirm-discussion
│   │   └── sentence_merge_llm.py    # LLM sentence merging
│   ├── config/                      # config.env, API keys
│   ├── templates/                   # Admin / manage UI
│   └── media/
└── data/                            # Optional data / SQL
```

---

## ⚡ Quick Start

### 1. Environment

```bash
# Python 3.10+
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment variables

Create `llm_review_disscusion/config/config.env`:

```env
DB_NAME=your_db
DB_USER=your_user
DB_PASSWORD=your_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

### 3. Database

```bash
cd llm_review_disscusion
python manage.py migrate
```

### 4. Run backend

```bash
cd llm_review_disscusion
python manage.py runserver
```

→ Backend: `http://127.0.0.1:8000/`. Log in with student/teacher ID (must exist in `school` / `accounts`).

### 5. Run frontend

```bash
cd frontend
npm install
npm run serve
```

→ Frontend dev server (proxies API to backend as configured).

---

## 📡 API Overview

| Category | Method | Path | Description |
|----------|--------|------|-------------|
| **Auth** | POST | `/api/jwt/create/` | Obtain JWT |
| **Auth** | GET | `/api/users/me/` | Current user |
| **Auth** | POST | `/api/users/me/avatar/` | Upload avatar |
| **Discussions** | GET | `/api/discussions/student/mine/` | Student: my discussions |
| **Discussions** | GET | `/api/discussions/student/mine/<id>/` | Student: discussion detail |
| **Discussions** | GET | `/api/discussions/teacher/mine/` | Teacher: my classes’ discussions |
| **Discussions** | GET / PATCH | `/api/discussions/teacher/mine/<id>/` | Teacher: detail & edit evaluation |
| **Discussions** | GET | `/api/discussions/teacher/all/` | Teacher: other classes |
| **Discussions** | GET | `/api/discussions/browse-history/` | Browse history |
| **Pipeline** | GET / POST | `/api/pipeline/tasks/` | List / create tasks |
| **Pipeline** | GET / PATCH | `/api/pipeline/tasks/<id>/` | Task detail / update |
| **Pipeline** | POST | `/api/pipeline/tasks/<id>/confirm-discussion/` | Confirm & write to discussion |

See `llm_review_disscusion/docs/all_api.md` (or `all_api.md` in repo) for full API docs.

---

## 📚 T-SEDA & Metrics

Built-in **T-SEDA** (Teacher Scheme for Educational Dialogue Analysis) reference: 10 dialogue codes (**E, B, IB, CH, IRE, R, CA, C, RD, G**) and:

- **Cognitive & participation**: CDI, IDI, MDI, KCI, CCI, BE  
- **Information entropy**: per-participant, group, normalized  
- **Behavior counts**: fR, fCH, fB, fCA, fIRE, fIB, fRD, fC, fE, fG  

Discussion detail views use **dual-axis (ratio + entropy) bar charts** for these metrics.

---

## 📄 License & Notes

- Documentation and code follow the current release; behavior is defined by the API and UI.
- **Production**: set a strong `SECRET_KEY`, disable `DEBUG`, and configure `ALLOWED_HOSTS` and related security options.

---

<p align="center">
  <sub>Built with Django · Vue · T-SEDA · Chart.js</sub>
</p>
