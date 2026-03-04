"""讨论与浏览历史的查询筛选辅助函数，供 views 调用。"""
from datetime import timedelta

from django.db.models import Q, IntegerField
from django.db.models.functions import Cast
from django.utils import timezone


def apply_time_filter(qs, request):
    """按请求参数筛选讨论。
    支持：days/weeks/months（预设，取第一个有效值）；timestamp_after、timestamp_before（自定义时间上下界，Unix 秒）；limit（最多条数）。
    """
    cutoff_ts = None
    days = request.query_params.get('days')
    weeks = request.query_params.get('weeks')
    months = request.query_params.get('months')
    if days is not None:
        try:
            n = int(days)
            if n > 0:
                cutoff_ts = int((timezone.now() - timedelta(days=n)).timestamp())
        except (ValueError, TypeError):
            pass
    if cutoff_ts is None and weeks is not None:
        try:
            n = int(weeks)
            if n > 0:
                cutoff_ts = int((timezone.now() - timedelta(weeks=n)).timestamp())
        except (ValueError, TypeError):
            pass
    if cutoff_ts is None and months is not None:
        try:
            n = int(months)
            if n > 0:
                cutoff_ts = int((timezone.now() - timedelta(days=n * 30)).timestamp())
        except (ValueError, TypeError):
            pass
    timestamp_after = request.query_params.get('timestamp_after')
    timestamp_before = request.query_params.get('timestamp_before')
    need_ts_filter = cutoff_ts is not None or timestamp_after is not None or timestamp_before is not None
    if need_ts_filter:
        qs = qs.annotate(ts_int=Cast('timestamp', IntegerField()))
        if cutoff_ts is not None:
            qs = qs.filter(ts_int__gte=cutoff_ts)
        if timestamp_after is not None:
            try:
                qs = qs.filter(ts_int__gte=int(timestamp_after))
            except (ValueError, TypeError):
                pass
        if timestamp_before is not None:
            try:
                qs = qs.filter(ts_int__lte=int(timestamp_before))
            except (ValueError, TypeError):
                pass
    limit = request.query_params.get('limit')
    if limit is not None:
        try:
            n = int(limit)
            if n > 0:
                qs = qs[:n]
        except (ValueError, TypeError):
            pass
    return qs


def apply_participant_filter(qs, request):
    """按参与人姓名/学号、教师姓名/工号筛选讨论。
    支持 query 参数：name（参与人姓名、学号、发言名，或教师姓名、工号，模糊匹配）。
    """
    name = (request.query_params.get('name') or '').strip()
    if not name:
        return qs
    qs = qs.filter(
        Q(participant__student__student_name__icontains=name)
        | Q(participant__student__student_id__icontains=name)
        | Q(participant__speaker_name__icontains=name)
        | Q(teacher__teacher_name__icontains=name)
        | Q(teacher__teacher_id__icontains=name)
    ).distinct()
    return qs


def apply_browse_history_time_filter(qs, request):
    """按浏览时间筛选 BrowseHistory。支持 days/weeks/months 或 timestamp_after、timestamp_before（Unix 秒）。"""
    cutoff = None
    days = request.query_params.get('days')
    weeks = request.query_params.get('weeks')
    months = request.query_params.get('months')
    if days is not None:
        try:
            n = int(days)
            if n > 0:
                cutoff = timezone.now() - timedelta(days=n)
        except (ValueError, TypeError):
            pass
    if cutoff is None and weeks is not None:
        try:
            n = int(weeks)
            if n > 0:
                cutoff = timezone.now() - timedelta(weeks=n)
        except (ValueError, TypeError):
            pass
    if cutoff is None and months is not None:
        try:
            n = int(months)
            if n > 0:
                cutoff = timezone.now() - timedelta(days=n * 30)
        except (ValueError, TypeError):
            pass
    if cutoff is not None:
        qs = qs.filter(browsed_at__gte=cutoff)
    ts_after = request.query_params.get('timestamp_after')
    ts_before = request.query_params.get('timestamp_before')
    if ts_after is not None:
        try:
            from datetime import datetime
            dt = datetime.utcfromtimestamp(int(ts_after))
            dt_aware = timezone.make_aware(dt, timezone.utc)
            qs = qs.filter(browsed_at__gte=dt_aware)
        except (ValueError, TypeError):
            pass
    if ts_before is not None:
        try:
            from datetime import datetime
            dt = datetime.utcfromtimestamp(int(ts_before))
            dt_aware = timezone.make_aware(dt, timezone.utc)
            qs = qs.filter(browsed_at__lte=dt_aware)
        except (ValueError, TypeError):
            pass
    return qs


def apply_browse_history_name_filter(qs, request):
    """按讨论主题、教师姓名/工号、参与人姓名/学号/发言名模糊筛选浏览记录。"""
    name = (request.query_params.get('name') or '').strip()
    if not name:
        return qs
    qs = qs.filter(
        Q(discussion__subject__icontains=name)
        | Q(discussion__teacher__teacher_name__icontains=name)
        | Q(discussion__teacher__teacher_id__icontains=name)
        | Q(discussion__participant__student__student_name__icontains=name)
        | Q(discussion__participant__student__student_id__icontains=name)
        | Q(discussion__participant__speaker_name__icontains=name)
    ).distinct()
    return qs
