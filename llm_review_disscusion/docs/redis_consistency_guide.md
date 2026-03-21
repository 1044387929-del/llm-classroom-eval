# Redis 缓存与 MySQL 数据一致性指南

## 一、当前 Redis 使用情况

项目已使用 Redis 缓存以下接口：

| 接口 | 缓存 Key 模式 | TTL | 失效策略 |
|------|---------------|-----|----------|
| 学生讨论列表 | `discussions:list:student:{user}:{page}:{hash}` | 2 分钟 | ❌ **未失效** |
| 教师我的讨论列表 | `discussions:list:teacher_mine:{user}:{page}:{hash}` | 2 分钟 | ❌ **未失效** |
| 教师全部讨论列表 | `discussions:list:teacher_all:{user}:{page}:{hash}` | 2 分钟 | ❌ **未失效** |
| 讨论详情（3 种） | `discussions:detail:*:{discussion_id}` | 5 分钟 | ✅ PATCH 时失效 |
| 发言列表 | `discussions:utterances:{discussion_id}` | 5 分钟 | ✅ PATCH 时失效 |
| 浏览历史列表 | `discussions:browse:{user}:{page}:{hash}` | 2 分钟 | ❌ **未失效** |
| 管理后台列表 | `manage:{prefix}:*` | 2 分钟 | ✅ 增删改后 delete_pattern |

---

## 二、Redis 与 MySQL 一致性原则

### 核心策略：Cache-Aside + 写时失效（Invalidate on Write）

```
读路径：先查 Redis → 未命中 → 查 MySQL → 回写 Redis
写路径：写 MySQL → 立即删除相关 Redis Key
```

### 实现要点

1. **所有写 MySQL 的地方**，写完后必须删除对应的缓存 Key
2. **TTL 是兜底**：即使漏了失效，最多 TTL 秒后也会过期，避免长期脏数据
3. **推荐用 Django signals**：在模型 `post_save` / `post_delete` 中统一失效，避免遗漏

### 一致性模式对比

| 模式 | 优点 | 缺点 | 适用 |
|------|------|------|------|
| **写时删除** (推荐) | 简单、强一致 | 删除后首次读会穿透 | 本项目 |
| 写时更新 | 读总命中 | 实现复杂、双写失败难处理 | 高读场景 |
| 仅靠 TTL | 实现最简单 | 最长 TTL 内可能脏读 | 弱一致可接受 |

---

## 三、当前一致性缺口

### 1. 讨论列表缓存未失效

**场景**：流水线 `write_pipeline_to_discussion` 创建新 Discussion 时，只调用了 `invalidate_discussion(disc.id)`，仅删除该讨论的**详情/发言**缓存，**未删除列表缓存**。

**影响**：新讨论出现后，学生/教师的列表页可能最多 2 分钟内仍显示旧数据。

**需失效的 Key 模式**：
- `discussions:list:student:*`（参与该讨论的学生）
- `discussions:list:teacher_mine:*`（负责该班级的教师）
- `discussions:list:teacher_all:*`（其他教师，可选）

### 2. 浏览历史列表缓存未失效

**场景**：用户查看讨论详情时，`BrowseHistory.objects.update_or_create` 会新增/更新浏览记录，但**未失效**该用户的 `discussions:browse:{user}:*` 缓存。

**影响**：用户刚浏览过的讨论，在浏览历史列表里可能要等 2 分钟才会出现。

### 3. Pipeline Options 未缓存

**接口**：`/api/pipeline/options/` 返回科目、教师、讨论列表。

**现状**：每次请求都查 MySQL（ClassTeacher、Discussion）。

**可优化**：按 `school_class_id` 缓存，TTL 2–5 分钟。失效时机：该班级的 ClassTeacher 或 Discussion 变更时。

---

## 四、推荐实现：Django Signals 统一失效

在 `discussions/signals.py` 中集中处理缓存失效，避免到处手写：

```python
# discussions/signals.py（示例）
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache

from .models import Discussion, Participant, Utterance, BrowseHistory
from utils.cache_helpers import (
    invalidate_discussion,
    cache_key_student_list,
    cache_key_teacher_mine_list,
    cache_key_teacher_all_list,
    cache_key_browse_history,
)
from school.models import ClassTeacher
from utils.cache_helpers import query_hash

def _invalidate_list_caches_for_discussion(discussion):
    """讨论变更时，失效相关列表缓存（用 delete_pattern 按前缀删）。"""
    try:
        c = cache
        if not hasattr(c, 'delete_pattern'):
            return
        # 学生列表：参与该讨论的学生
        for p in discussion.participant_set.select_related('student').all():
            if p.student_id:
                c.delete_pattern(f"discussions:list:student:{p.student_id}:*")
        # 教师列表：负责该班级的教师
        if discussion.school_class_id:
            teacher_ids = ClassTeacher.objects.filter(
                school_class_id=discussion.school_class_id
            ).values_list('teacher__teacher_id', flat=True).distinct()
            for tid in teacher_ids:
                if tid:
                    c.delete_pattern(f"discussions:list:teacher_mine:{tid}:*")
                    c.delete_pattern(f"discussions:list:teacher_all:{tid}:*")
    except Exception:
        pass

@receiver(post_save, sender=Discussion)
@receiver(post_delete, sender=Discussion)
def on_discussion_changed(sender, instance, **kwargs):
    invalidate_discussion(cache, instance.id)
    _invalidate_list_caches_for_discussion(instance)

@receiver(post_save, sender=Participant)
@receiver(post_delete, sender=Participant)
def on_participant_changed(sender, instance, **kwargs):
    if instance.discussion_id:
        invalidate_discussion(cache, instance.discussion_id)
        _invalidate_list_caches_for_discussion(instance.discussion)

@receiver(post_save, sender=Utterance)
@receiver(post_delete, sender=Utterance)
def on_utterance_changed(sender, instance, **kwargs):
    if getattr(instance, 'discussion_id', None):
        invalidate_discussion(cache, instance.discussion_id)

@receiver(post_save, sender=BrowseHistory)
@receiver(post_delete, sender=BrowseHistory)
def on_browse_history_changed(sender, instance, **kwargs):
    try:
        if hasattr(cache, 'delete_pattern') and instance.user_id:
            cache.delete_pattern(f"discussions:browse:{instance.username}:*")
    except Exception:
        pass
```

在 `discussions/apps.py` 中注册：

```python
class DiscussionsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'discussions'
    verbose_name = '讨论'

    def ready(self):
        import discussions.signals  # noqa: F401
```

---

## 五、Pipeline Options 缓存（可选）

在 `utils/cache_helpers.py` 增加：

```python
PIPELINE_OPTIONS_TTL = 3 * 60  # 3 分钟

def cache_key_pipeline_options(school_class_id):
    return f"pipeline:options:{school_class_id}"

def invalidate_pipeline_options(school_class_id):
    try:
        cache.delete(cache_key_pipeline_options(school_class_id))
    except Exception:
        pass
```

在 `PipelineOptionsAPIView` 中先读缓存，未命中再查库并写入。在 `Discussion` / `ClassTeacher` 的 `post_save` 中对该 `school_class_id` 调用 `invalidate_pipeline_options`。

---

## 六、总结

| 项目 | 操作 |
|------|------|
| 讨论详情/发言 | 已正确失效，保持现状 |
| 讨论列表 | 增加 signals，在 Discussion/Participant 变更时按前缀 delete_pattern |
| 浏览历史列表 | 增加 BrowseHistory 的 signal，失效 `discussions:browse:{username}:*` |
| Pipeline Options | 可选：按 school_class 缓存 + 对应 signal 失效 |
| Pipeline GroupMembers | 变更不频繁，可用短 TTL 缓存；或保持不缓存 |

建议优先补齐**讨论列表**和**浏览历史**的失效逻辑，再视 QPS 决定是否对 Pipeline Options 做缓存。

---

## 七、流水线只读接口扩展（已实现）

| 接口 | Redis Key | TTL | 失效时机 |
|------|-----------|-----|----------|
| `GET /api/pipeline/options/` | `pipeline:options:{class_id}` | 3 分钟 | `Discussion` 增删改；`ClassTeacher` 增删改 |
| `GET /api/pipeline/group-members/` | `pipeline:group_members:{student_id}` | 2 分钟 | `Student` / `StudentVoiceProfile` 增删改（同组全员） |
| `GET /api/pipeline/live-ws-config/` | `pipeline:live_ws:{user_id}:{ids_hash}` | 1 分钟 | 同组任一人声纹变更（有账号的用户） |
| `GET /api/pipeline/tasks/` 列表 | `pipeline:tasks:list:{owner_id}:...` | 90 秒 | `PipelineTask` 增删改 |

**说明**：`live-refine-label` 为 POST 且依赖请求体，**不缓存**。任务详情 `retrieve`、各 `@action` 仍以数据库为准，避免步骤状态复杂导致脏读。
