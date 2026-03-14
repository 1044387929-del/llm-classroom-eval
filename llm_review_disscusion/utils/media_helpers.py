"""
媒体与头像 URL 辅助：默认头像、按用户查头像、批量头像缓存、FileField 绝对 URL。
供 discussions、accounts、pipeline 等 app 复用。
"""
from django.conf import settings

from accounts.models import User


def get_default_avatar_url(request=None):
    """返回默认头像 URL，不查库。"""
    default_path = getattr(settings, 'AVATAR_DEFAULT_PATH', 'avatars/dog_head.png')
    url = (getattr(settings, 'MEDIA_URL', '/media/') or '/media/').rstrip('/') + '/' + default_path.lstrip('/')
    return request.build_absolute_uri(url) if request else url


def get_avatar_url(request, username, avatar_cache=None):
    """
    根据学号/工号返回头像完整 URL，无则返回默认头像。
    若传入 avatar_cache（dict username -> url），则优先查缓存，避免 N+1。
    """
    if avatar_cache is not None and username in avatar_cache:
        return avatar_cache[username]
    if not username:
        return get_default_avatar_url(request)
    user = User.objects.filter(username=username).first()
    if user and getattr(user, 'avatar', None) and user.avatar:
        return request.build_absolute_uri(user.avatar.url) if request else user.avatar.url
    return get_default_avatar_url(request)


def build_avatar_cache(request, usernames):
    """
    批量查询 User 头像，返回 {username: url}，用于序列化时避免 N+1。
    usernames: 可迭代，元素为 str 或 None（None 会得到默认头像）。
    """
    usernames = [u for u in usernames if u]
    if not usernames:
        return {}
    default_url = get_default_avatar_url(request)
    users = User.objects.filter(username__in=usernames).only('username', 'avatar')
    cache = {}
    for u in users:
        url = default_url
        if getattr(u, 'avatar', None) and u.avatar:
            url = request.build_absolute_uri(u.avatar.url) if request else u.avatar.url
        cache[u.username] = url
    for u in usernames:
        if u not in cache:
            cache[u] = default_url
    return cache


def build_avatar_cache_for_discussions(request, discussions):
    """从一批 Discussion 实例中收集参与人/教师 username，批量查头像，返回 avatar_cache。"""
    usernames = set()
    for d in discussions:
        tid = getattr(d, 'teacher_id', None)
        if tid:
            usernames.add(tid)
        participant_set = getattr(d, 'participant_set', None)
        if participant_set is not None:
            for p in participant_set.all():
                st = getattr(p, 'student', None)
                if st and getattr(st, 'student_id', None):
                    usernames.add(st.student_id)
    return build_avatar_cache(request, usernames)


def build_media_absolute_url(request, file_field):
    """
    将 FileField/ImageField 转为绝对 URL，供 API 返回。
    request 为 None 时返回相对路径；file_field 为空时返回 None。
    """
    if not file_field:
        return None
    url = file_field.url
    return request.build_absolute_uri(url) if request and url else url
