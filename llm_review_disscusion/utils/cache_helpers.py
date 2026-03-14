"""
讨论接口 Redis 缓存：key 构建、TTL、失效。
与 settings.CACHES 配合使用，需安装 django-redis：pip install django-redis
"""
import hashlib
import json

# TTL（秒）
CACHE_LIST_TTL = 2 * 60          # 列表 2 分钟
CACHE_DETAIL_TTL = 5 * 60        # 详情 5 分钟
CACHE_UTTERANCES_TTL = 5 * 60    # 发言列表 5 分钟
CACHE_BROWSE_TTL = 2 * 60        # 浏览历史 2 分钟


def query_hash(query_params):
    """根据 query_params 生成短哈希，用于 cache key、去重等。可被其他模块复用。"""
    items = sorted(query_params.items()) if query_params else []
    raw = json.dumps(items, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def cache_key_student_list(user_id, request):
    return f"discussions:list:student:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def cache_key_teacher_mine_list(user_id, request):
    return f"discussions:list:teacher_mine:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def cache_key_teacher_all_list(user_id, request):
    return f"discussions:list:teacher_all:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def cache_key_detail_student(discussion_id):
    return f"discussions:detail:student:{discussion_id}"


def cache_key_detail_teacher_mine(discussion_id):
    return f"discussions:detail:teacher_mine:{discussion_id}"


def cache_key_detail_teacher_all(discussion_id):
    return f"discussions:detail:teacher_all:{discussion_id}"


def cache_key_utterances(discussion_id):
    return f"discussions:utterances:{discussion_id}"


def cache_key_browse_history(user_id, request):
    return f"discussions:browse:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def invalidate_discussion(cache_backend, discussion_id):
    """教师 PATCH 讨论后调用：删除该讨论的详情与发言缓存。"""
    for key_fn in (cache_key_detail_student, cache_key_detail_teacher_mine, cache_key_detail_teacher_all, cache_key_utterances):
        try:
            cache_backend.delete(key_fn(discussion_id))
        except Exception:
            pass


# ---------- 管理后台列表缓存（Redis 加速） ----------
MANAGE_CACHE_TTL = 2 * 60  # 管理列表页缓存 2 分钟


def cache_key_manage_list(prefix, request):
    """管理后台列表页 cache key：prefix + page + 查询参数哈希。"""
    page = request.GET.get("page", "1")
    q = (request.GET.get("q") or "").strip()
    return f"manage:{prefix}:{page}:{query_hash(request.GET)}"


def invalidate_manage_list(prefix):
    """管理后台增删改后使对应列表缓存失效。使用 Redis 2 号库（caches['manage']）。"""
    from django.core.cache import caches
    try:
        cache = caches["manage"]
        if hasattr(cache, "delete_pattern"):
            cache.delete_pattern(f"manage:{prefix}*")
    except Exception:
        pass
