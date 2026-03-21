"""
此脚本用于构建讨论接口的 Redis 缓存 key，并设置 TTL。
并提供失效缓存的方法。
同时提供 JSON 缓存读写、JSON 序列化、JSON HttpResponse 等通用工具。
@author: hanfengwu
@date: 2026-03-21
"""
import hashlib
import json
from typing import Final, List, Tuple, Union, Any, Generator
from django.http import HttpRequest, HttpResponse
from django.core.cache import cache

# TTL（秒），TTL是指缓存过期时间，单位为秒。
CACHE_LIST_TTL: Final[int] = 2 * 60          # 列表 2 分钟
CACHE_DETAIL_TTL: Final[int] = 5 * 60        # 详情 5 分钟
CACHE_UTTERANCES_TTL: Final[int] = 5 * 60    # 发言列表 5 分钟
CACHE_BROWSE_TTL: Final[int] = 2 * 60        # 浏览历史 2 分钟

# 流水线只读接口（科目/教师/讨论下拉、同组成员、任务列表、实时转写配置）
CACHE_PIPELINE_OPTIONS_TTL: Final[int] = 3 * 60       # 表单下拉 3 分钟
CACHE_PIPELINE_GROUP_MEMBERS_TTL: Final[int] = 2 * 60   # 同组成员 2 分钟
CACHE_PIPELINE_TASKS_LIST_TTL: Final[int] = 90          # 任务列表 90 秒（状态常变）
CACHE_PIPELINE_LIVE_WS_TTL: Final[int] = 60             # 声纹 embedding 1 分钟


def query_hash(query_params: dict) -> str:
    """根据 query_params 生成短哈希，用于 cache key、去重等。可被其他模块复用。"""
    items = sorted(query_params.items()) if query_params else []
    raw = json.dumps(items, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def json_dumps_safe(obj: Any) -> str:
    """统一 JSON 序列化：ensure_ascii=False、default=str 支持 datetime 等。"""
    return json.dumps(obj, ensure_ascii=False, default=str)


def cache_get_json(key: str) -> Any:
    """从缓存读取 JSON 字符串并解析为对象。失败或未命中返回 None。"""
    try:
        raw = cache.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception:
        return None


def cache_set_json(key: str, data: Any, timeout: int) -> None:
    """将对象序列化为 JSON 写入缓存。失败静默忽略。"""
    try:
        cache.set(key, json_dumps_safe(data), timeout)
    except Exception:
        pass


def json_http_response(data: Any, status: int = 200) -> HttpResponse:
    """返回 JSON 格式的 HttpResponse，统一 content_type 和序列化。"""
    return HttpResponse(
        json_dumps_safe(data),
        content_type='application/json; charset=utf-8',
        status=status,
    )


def cache_key_student_list(user_id: str, request: HttpRequest) -> str:
    """
    学生讨论列表缓存 key：user_id + page + 查询参数哈希。
    @param user_id: 学生用户ID
    @param request: 请求对象
    @return: 缓存key
    """
    return f"discussions:list:student:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def cache_key_teacher_mine_list(user_id: str, request: HttpRequest) -> str:
    """
    教师我的讨论列表缓存 key：user_id + page + 查询参数哈希。
    @param user_id: 教师用户ID
    @param request: 请求对象
    @return: 缓存key
    """
    return f"discussions:list:teacher_mine:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def cache_key_teacher_all_list(user_id: str, request: HttpRequest) -> str:
    """
    教师全部讨论列表缓存 key：user_id + page + 查询参数哈希。
    @param user_id: 教师用户ID
    @param request: 请求对象
    @return: 缓存key
    """
    return f"discussions:list:teacher_all:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def cache_key_detail_student(discussion_id: str) -> str:
    """
    学生讨论详情缓存 key：discussion_id。
    @param discussion_id: 讨论ID
    @return: 缓存key
    """
    return f"discussions:detail:student:{discussion_id}"


def cache_key_detail_teacher_mine(discussion_id: str) -> str:
    """
    教师我的讨论详情缓存 key：discussion_id。
    @param discussion_id: 讨论ID
    @return: 缓存key
    """
    return f"discussions:detail:teacher_mine:{discussion_id}"


def cache_key_detail_teacher_all(discussion_id: str) -> str:
    """
    教师全部讨论详情缓存 key：discussion_id。
    @param discussion_id: 讨论ID
    @return: 缓存key
    """
    return f"discussions:detail:teacher_all:{discussion_id}"


def cache_key_utterances(discussion_id: str) -> str:
    """
    发言列表缓存 key：discussion_id。
    @param discussion_id: 讨论ID
    @return: 缓存key
    """
    return f"discussions:utterances:{discussion_id}"


def cache_key_browse_history(user_id: str, request: HttpRequest) -> str:
    """
    浏览历史列表缓存 key：user_id + page + 查询参数哈希。
    @param user_id: 用户ID
    @param request: 请求对象
    @return: 缓存key
    """
    return f"discussions:browse:{user_id}:{request.GET.get('page', '1')}:{query_hash(request.GET)}"


def invalidate_discussion(cache_backend: Any, discussion_id: str):
    """
    教师 PATCH 讨论后调用：删除该讨论的详情与发言缓存。
    @param cache_backend: 缓存后端
    @param discussion_id: 讨论ID
    @return: 缓存key
    """
    for key_fn in (cache_key_detail_student, cache_key_detail_teacher_mine, cache_key_detail_teacher_all, cache_key_utterances):
        try:
            cache_backend.delete(key_fn(discussion_id))
        except Exception:
            pass


def invalidate_list_caches_for_student(student_id: str) -> None:
    """
    删除某学生的讨论列表缓存（参与讨论变更时调用）。
    @param student_id: 学生ID
    @return: 缓存key
    """
    if not student_id:
        return
    try:
        from django.core.cache import cache
        if hasattr(cache, 'delete_pattern'):
            cache.delete_pattern(f"discussions:list:student:{student_id}:*")
    except Exception:
        pass


def invalidate_list_caches_for_teacher(teacher_id: str) -> None:
    """
    删除某教师的讨论列表缓存（所教班级讨论变更时调用）。
    @param teacher_id: 教师ID
    @return: 缓存key
    """
    if not teacher_id:
        return
    try:
        from django.core.cache import cache
        if hasattr(cache, 'delete_pattern'):
            cache.delete_pattern(f"discussions:list:teacher_mine:{teacher_id}:*")
            cache.delete_pattern(f"discussions:list:teacher_all:{teacher_id}:*")
    except Exception:
        pass


def invalidate_browse_history_for_user(username: str) -> None:
    """
    删除某用户的浏览历史列表缓存。
    @param username: 用户名
    @return: 缓存key
    """
    if not username:
        return
    try:
        from django.core.cache import cache
        if hasattr(cache, 'delete_pattern'):
            cache.delete_pattern(f"discussions:browse:{username}:*")
    except Exception:
        pass


# ---------- 流水线只读接口缓存 ----------

def cache_key_pipeline_options(class_id_str: str) -> str:
    """
    班级编号（Class.class_id）。
    @param class_id_str: 班级ID
    @return: 缓存key
    """
    return f"pipeline:options:{class_id_str}"


def cache_key_pipeline_group_members(student_id: str) -> str:
    """
    同班同组成员列表（按当前学生）。
    @param student_id: 学生ID
    @return: 缓存key
    """
    return f"pipeline:group_members:{student_id}"


def cache_key_pipeline_tasks_list(owner_user_id: str, request: HttpRequest) -> str:
    """
    当前用户的任务分页列表。
    @param owner_user_id: 用户ID
    @param request: 请求对象
    @return: 缓存key
    """
    qp = getattr(request, 'query_params', request.GET)
    return (
        f"pipeline:tasks:list:{owner_user_id}:"
        f"{qp.get('page', '1')}:"
        f"{qp.get('page_size', '20')}:"
        f"{query_hash(qp)}"
    )


def cache_key_pipeline_live_ws(user_id: str, student_ids_tuple: Union[List[str], Tuple[str]]) -> str:
    """
    实时转写配置：user + 参与学号集合的哈希（排序后稳定）。
    @param user_id: 用户ID
    @param student_ids_tuple: 已排序的学号元组或逗号拼接字符串
    @return: 缓存key
    """
    if isinstance(student_ids_tuple, (list, tuple)):
        sig = ','.join(sorted(str(x) for x in student_ids_tuple))
    else:
        sig = str(student_ids_tuple)
    return f"pipeline:live_ws:{user_id}:{hashlib.md5(sig.encode()).hexdigest()[:16]}"


def invalidate_pipeline_options_for_class(class_id_str: str) -> None:
    """
    班级科目/教师/讨论下拉：Discussion 或 ClassTeacher 变更时调用。
    @param class_id_str: 班级ID
    @return: 缓存key
    """
    if not class_id_str:
        return
    try:
        from django.core.cache import cache
        cache.delete(cache_key_pipeline_options(class_id_str))
    except Exception:
        pass


def invalidate_pipeline_group_members_for_student(student_id: str) -> None:
    """
    某学生视角的同组成员缓存。
    @param student_id: 学生ID
    @return: 缓存key
    """
    if not student_id:
        return
    try:
        from django.core.cache import cache
        cache.delete(cache_key_pipeline_group_members(student_id))
    except Exception:
        pass


def invalidate_pipeline_group_members_for_peers(school_class_id: str, group_id: str) -> None:
    """
    同班同组所有学生的 group_members 缓存（声纹/成员变更时）。
    @param school_class_id: 班级ID
    @param group_id: 小组ID
    @return: 缓存key
    """
    if school_class_id is None or group_id is None:
        return
    try:
        from django.core.cache import cache
        from school.models import Student
        for sid in Student.objects.filter(
            school_class_id=school_class_id,
            group_id=group_id,
        ).values_list('student_id', flat=True):
            if sid:
                cache.delete(cache_key_pipeline_group_members(sid))
    except Exception:
        pass


def invalidate_pipeline_tasks_list_for_user(owner_user_id: str) -> None:
    """
    某用户全部任务列表分页缓存。
    @param owner_user_id: 用户ID
    @return: 缓存key
    """
    if not owner_user_id:
        return
    try:
        from django.core.cache import cache
        if hasattr(cache, 'delete_pattern'):
            cache.delete_pattern(f"pipeline:tasks:list:{owner_user_id}:*")
    except Exception:
        pass


def invalidate_pipeline_live_ws_for_user(user_id: str) -> None:
    """
    某用户全部 live-ws 缓存（声纹变更时）。
    @param user_id: 用户ID
    @return: 缓存key
    """
    if not user_id:
        return
    try:
        from django.core.cache import cache
        if hasattr(cache, 'delete_pattern'):
            cache.delete_pattern(f"pipeline:live_ws:{user_id}:*")
    except Exception:
        pass


def invalidate_pipeline_live_ws_for_group(school_class_id: str, group_id: str) -> None:
    """
    同班同组内已绑定账号的用户，失效其 live-ws 缓存（任一人声纹变更时）。
    @param school_class_id: 班级ID
    @param group_id: 小组ID
    @return: 缓存key
    """
    if school_class_id is None or group_id is None:
        return
    try:
        from school.models import Student
        for uid in Student.objects.filter(
            school_class_id=school_class_id,
            group_id=group_id,
            user_id__isnull=False,
        ).values_list('user_id', flat=True).distinct():
            if uid:
                invalidate_pipeline_live_ws_for_user(uid)
    except Exception:
        pass


# ---------- 管理后台列表缓存（Redis 加速） ----------
MANAGE_CACHE_TTL: Final[int] = 2 * 60  # 管理列表页缓存 2 分钟


def cache_key_manage_list(prefix: str, request: HttpRequest) -> str:
    """
    管理后台列表页 cache key：prefix + page + 查询参数哈希。
    @param prefix: 前缀
    @param request: 请求对象
    @return: 缓存key
    """
    page = request.GET.get("page", "1")
    q = (request.GET.get("q") or "").strip()
    return f"manage:{prefix}:{page}:{query_hash(request.GET)}"


def invalidate_manage_list(prefix: str) -> None:
    """
    管理后台增删改后使对应列表缓存失效。使用 Redis 2 号库（caches['manage']）。
    @param prefix: 前缀
    @return: 缓存key
    """
    from django.core.cache import caches
    try:
        cache = caches["manage"]
        if hasattr(cache, "delete_pattern"):
            cache.delete_pattern(f"manage:{prefix}*")
    except Exception:
        pass
