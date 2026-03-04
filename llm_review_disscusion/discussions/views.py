from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.pagination import PageNumberPagination

from django.conf import settings
from django.db.models import Prefetch, Q
from django.db.models.functions import Cast
from django.db.models import IntegerField
from django.utils import timezone
from datetime import timedelta

from .models import Discussion, Utterance, Participant, BrowseHistory
from school.models import Student, Teacher, ClassTeacher
from accounts.models import User

# Discussion 表字段（用于序列化）；教师、对话记录、参与者通过关联模型带出
DISCUSSION_FIELDS = [
    'id', 'timestamp', 'group_id', 'subject',
    'total_utterances', 'participant_count',
    'group_CDI', 'group_IDI', 'group_MDI', 'group_KCI', 'group_CCI', 'group_BE',
    'group_entropy_H', 'group_Ts',
    'group_fR', 'group_fCH', 'group_fB', 'group_fCA',
    'group_fIRE', 'group_fIB', 'group_fRD', 'group_fC', 'group_fE', 'group_fG',
    'ai_group_evaluation', 'teacher_group_evaluation',
    'school_class_id', 'teacher_id',
]
# Utterance 返回字段：发言人、次序、内容、标签
UTTERANCE_FIELDS = ('sequence', 'speaker_name', 'text', 'tag_code', 'time_start', 'time_end', 'annotation_reason')

# Participant 返回字段：个人指标与评语；学号/姓名/性别来自关联 Student
PARTICIPANT_FIELDS = (
    'speaker_name', 'group_inner_id',
    'Ts', 'CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE',
    'total_duration_sec', 'avg_duration_sec', 'total_chars', 'avg_speech_rate', 'speech_frequency_ratio',
    'entropy_H', 'fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG',
    'ai_evaluation', 'ai_suggestion', 'teacher_evaluation', 'teacher_suggestion', 'speech_rates',
)

def _apply_time_filter(qs, request):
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


def _apply_participant_filter(qs, request):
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


class StudentMyDiscussionsAPIView(APIView):
    """学生登录后，先查参与的讨论 id，再用 id 在 Discussion 模型里查完整信息返回。
    GET /api/discussions/student/mine/
    返回含 student 段（与教师 API 的 teacher 段对称）。
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {"detail": "当前账号不是学生或学号不存在，无法查询讨论列表。"},
                status=status.HTTP_403_FORBIDDEN,
            )
        student_segment = {
            "student_id": student.student_id,
            "student_name": getattr(student, "student_name", None),
        }
        # 1. 跨表：通过 Participant 反查该学生参与过的讨论 id（Participant.student 按学号关联）
        discussion_ids = list(
            Discussion.objects
            .filter(participant__student__student_id=student.student_id)
            .distinct()
            .values_list('id', flat=True)
        )
        if not discussion_ids:
            return Response({
                "student": student_segment,
                "count": 0,
                "total_pages": 0,
                "current_page": 1,
                "page_size": getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12),
                "next": None,
                "previous": None,
                "results": [],
            })
        # 2. 跨表：prefetch 发言 + Participant（带 Student），教师名用 teacher_id 查 Teacher
        qs = (
            Discussion.objects
            .filter(id__in=discussion_ids)
            .select_related('teacher', 'school_class')
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
            )
            .order_by('-timestamp')
        )
        qs = _apply_participant_filter(qs, request)
        qs = _apply_time_filter(qs, request)
        paginator = PageNumberPagination()
        paginator.page_size = getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12)
        page_qs = paginator.paginate_queryset(qs, request)
        teacher_ids = [getattr(d, 'teacher_id', None) for d in page_qs if getattr(d, 'teacher_id', None)]
        teacher_map = {}
        if teacher_ids:
            for t in Teacher.objects.filter(teacher_id__in=teacher_ids).values('teacher_id', 'teacher_name'):
                teacher_map[t['teacher_id']] = t['teacher_name']
        results = [_discussion_to_dict(d, teacher_map) for d in page_qs]
        return Response({
            "student": student_segment,
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        })


def _get_avatar_url(request, username):
    """根据学号/工号返回对应用户头像的完整 URL，无则返回默认头像 URL。"""
    if not username:
        default_path = getattr(settings, 'AVATAR_DEFAULT_PATH', 'avatars/dog_head.png')
        url = (getattr(settings, 'MEDIA_URL', '/media/') or '/media/').rstrip('/') + '/' + default_path.lstrip('/')
        return request.build_absolute_uri(url) if request else url
    user = User.objects.filter(username=username).first()
    if user and getattr(user, 'avatar', None) and user.avatar:
        return request.build_absolute_uri(user.avatar.url) if request else user.avatar.url
    default_path = getattr(settings, 'AVATAR_DEFAULT_PATH', 'avatars/dog_head.png')
    url = (getattr(settings, 'MEDIA_URL', '/media/') or '/media/').rstrip('/') + '/' + default_path.lstrip('/')
    return request.build_absolute_uri(url) if request else url


def _discussion_detail_add_avatar_urls(request, discussion_dict):
    """为讨论详情中的教师与每位参与者补充头像 URL（原地修改 discussion_dict）。"""
    discussion_dict['teacher_avatar_url'] = _get_avatar_url(request, discussion_dict.get('teacher_id'))
    for p in discussion_dict.get('participants') or []:
        p['avatar_url'] = _get_avatar_url(request, p.get('student_id'))


def _participant_to_dict(p):
    """将 Participant 转为字典：id（用于教师 PATCH 更新评价/建议）+ 个人表现指标 + 关联 Student 的学号、姓名、性别。"""
    out = {f: getattr(p, f) for f in PARTICIPANT_FIELDS}
    out['id'] = p.pk
    if getattr(p, 'student', None):
        st = p.student
        out['student_id'] = getattr(st, 'student_id', None)
        out['student_name'] = getattr(st, 'student_name', None)
        out['gender'] = getattr(st, 'gender', None)
    else:
        out['student_id'] = None
        out['student_name'] = None
        out['gender'] = None
    return out


def _discussion_to_dict(d, teacher_map=None):
    """将一条 Discussion 转为 API 返回的字典（含 utterances、teacher_name、participants 个人表现）。
    teacher_map 可选；若未传且 d 已 select_related('teacher')，则从 d.teacher 取教师名。"""
    row = {f: getattr(d, f) for f in DISCUSSION_FIELDS}
    row['school_class_name'] = getattr(getattr(d, 'school_class', None), 'class_name', None)
    if teacher_map is not None:
        row['teacher_name'] = teacher_map.get(getattr(d, 'teacher_id', None))
    else:
        row['teacher_name'] = getattr(getattr(d, 'teacher', None), 'teacher_name', None)
    seen_seq = set()
    utterances = []
    for u in d.utterance_set.all():
        if u.sequence not in seen_seq:
            seen_seq.add(u.sequence)
            utterances.append({f: getattr(u, f) for f in UTTERANCE_FIELDS})
    row['utterances'] = utterances
    # 跨表 Participant：该场讨论下所有参与者的个人表现数据（指标 + 评语 + 学号/姓名/性别）
    row['participants'] = [_participant_to_dict(p) for p in d.participant_set.all()]
    return row


class StudentDiscussionDetailAPIView(APIView):
    """GET 返回当前学生参与的某一场讨论的完整详情（同列表单条结构）。
    GET /api/discussions/student/mine/<id>/
    返回含 student 段（与教师 API 的 teacher 段对称）。
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {"detail": "当前账号不是学生或学号不存在。"},
                status=status.HTTP_403_FORBIDDEN,
            )
        student_segment = {
            "student_id": student.student_id,
            "student_name": getattr(student, "student_name", None),
        }
        # 仅允许查看自己参与过的讨论（Participant.student 按学号关联）
        participated = Discussion.objects.filter(
            id=discussion_id,
            participant__student__student_id=student.student_id
        ).exists()
        if not participated:
            return Response({"detail": "未参与该讨论或讨论不存在。"}, status=status.HTTP_404_NOT_FOUND)
        qs = (
            Discussion.objects
            .filter(id=discussion_id)
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
            )
        )
        d = qs.first()
        if not d:
            return Response({"detail": "讨论不存在。"}, status=status.HTTP_404_NOT_FOUND)
        teacher_ids = [getattr(d, 'teacher_id', None)] if getattr(d, 'teacher_id', None) else []
        teacher_map = {}
        if teacher_ids:
            for t in Teacher.objects.filter(teacher_id__in=teacher_ids).values('teacher_id', 'teacher_name'):
                teacher_map[t['teacher_id']] = t['teacher_name']
        BrowseHistory.objects.update_or_create(
            user=request.user,
            discussion=d,
            defaults={
                'username': request.user.username,
                'user_type': getattr(request.user, 'user_type', 'student'),
                'browsed_at': timezone.now(),
            },
        )
        disc = _discussion_to_dict(d, teacher_map)
        _discussion_detail_add_avatar_urls(request, disc)
        return Response({
            "student": student_segment,
            "discussion": disc,
        })


class TeacherMyDiscussionsAPIView(APIView):
    """教师登录后，用教师 id 锁定所教班级（ClassTeacher），再按班级 id 查该班级所有讨论。
    GET /api/discussions/teacher/mine/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            teacher = Teacher.objects.get(teacher_id=request.user.username)
        except Teacher.DoesNotExist:
            return Response(
                {"detail": "当前账号不是教师或工号不存在，无法查询讨论列表。"},
                status=status.HTTP_403_FORBIDDEN,
            )
        # 跨表：教师 id -> ClassTeacher -> 该教师所教班级的 class_id 列表
        class_ids = list(
            ClassTeacher.objects
            .filter(teacher__teacher_id=teacher.teacher_id)
            .values_list('school_class_id', flat=True)
            .distinct()
        )
        if not class_ids:
            teacher_segment = {
                "teacher_id": teacher.teacher_id,
                "teacher_name": getattr(teacher, "teacher_name", None),
            }
            return Response({
                "teacher": teacher_segment,
                "count": 0,
                "total_pages": 0,
                "current_page": 1,
                "page_size": getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12),
                "next": None,
                "previous": None,
                "results": [],
            })
        # 跨表：按班级 id 查 Discussion（school_class 关联 Class，class_id 对应）
        qs = (
            Discussion.objects
            .filter(school_class__class_id__in=class_ids)
            .select_related('teacher', 'school_class')
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
            )
            .order_by('-timestamp')
        )
        qs = _apply_participant_filter(qs, request)
        qs = _apply_time_filter(qs, request)
        paginator = PageNumberPagination()
        paginator.page_size = getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12)
        page_qs = paginator.paginate_queryset(qs, request)
        results = [_discussion_to_dict(d, teacher_map=None) for d in page_qs]
        teacher_segment = {
            "teacher_id": teacher.teacher_id,
            "teacher_name": getattr(teacher, "teacher_name", None),
        }
        return Response({
            "teacher": teacher_segment,
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        })


def _get_teacher_discussion_or_403_404(request, discussion_id):
    """仅负责该讨论所在班级的教师可访问。返回 (teacher, d) 或 (None, Response)。学生/非教师 403，未负责该讨论 404。"""
    try:
        teacher = Teacher.objects.get(teacher_id=request.user.username)
    except Teacher.DoesNotExist:
        return None, Response(
            {"detail": "当前账号不是教师或工号不存在，无法修改评价。"},
            status=status.HTTP_403_FORBIDDEN,
        )
    class_ids = list(
        ClassTeacher.objects
        .filter(teacher__teacher_id=teacher.teacher_id)
        .values_list('school_class_id', flat=True)
        .distinct()
    )
    if not class_ids:
        return None, Response({"detail": "未负责任何班级或讨论不存在。"}, status=status.HTTP_404_NOT_FOUND)
    d = (
        Discussion.objects
        .filter(id=discussion_id, school_class__class_id__in=class_ids)
        .select_related('teacher', 'school_class')
        .prefetch_related(
            Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
            Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
        )
        .first()
    )
    if not d:
        return None, Response({"detail": "未负责该讨论或讨论不存在，无法修改。"}, status=status.HTTP_404_NOT_FOUND)
    return teacher, d


class TeacherAllDiscussionsAPIView(APIView):
    """教师：查看所有其他讨论（非自己所教班级的讨论）分页列表。
    GET /api/discussions/teacher/all/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            teacher = Teacher.objects.get(teacher_id=request.user.username)
        except Teacher.DoesNotExist:
            return Response(
                {"detail": "当前账号不是教师或工号不存在，无法查询讨论列表。"},
                status=status.HTTP_403_FORBIDDEN,
            )
        class_ids = list(
            ClassTeacher.objects
            .filter(teacher__teacher_id=teacher.teacher_id)
            .values_list('school_class_id', flat=True)
            .distinct()
        )
        qs = (
            Discussion.objects
            .exclude(school_class__class_id__in=class_ids)
            .select_related('teacher', 'school_class')
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
            )
            .order_by('-timestamp')
        )
        qs = _apply_participant_filter(qs, request)
        qs = _apply_time_filter(qs, request)
        paginator = PageNumberPagination()
        paginator.page_size = (getattr(settings, 'REST_FRAMEWORK', None) or {}).get('PAGE_SIZE', 12)
        page_qs = paginator.paginate_queryset(qs, request)
        results = [_discussion_to_dict(d, teacher_map=None) for d in page_qs]
        teacher_segment = {
            "teacher_id": teacher.teacher_id,
            "teacher_name": getattr(teacher, "teacher_name", None),
        }
        return Response({
            "teacher": teacher_segment,
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        })


def _get_teacher_all_discussion_or_403_404(request, discussion_id):
    """讨论必须不在教师自己所教班级内。返回 (teacher, d) 或 (None, Response)。"""
    try:
        teacher = Teacher.objects.get(teacher_id=request.user.username)
    except Teacher.DoesNotExist:
        return None, Response(
            {"detail": "当前账号不是教师或工号不存在。"},
            status=status.HTTP_403_FORBIDDEN,
        )
    class_ids = list(
        ClassTeacher.objects
        .filter(teacher__teacher_id=teacher.teacher_id)
        .values_list('school_class_id', flat=True)
        .distinct()
    )
    d = (
        Discussion.objects
        .exclude(school_class__class_id__in=class_ids)
        .filter(id=discussion_id)
        .select_related('teacher', 'school_class')
        .prefetch_related(
            Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
            Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
        )
        .first()
    )
    if not d:
        return None, Response({"detail": "该讨论不存在或属于您所教班级，无法在此查看。"}, status=status.HTTP_404_NOT_FOUND)
    return teacher, d


class TeacherAllDiscussionDetailAPIView(APIView):
    """GET 返回某场讨论的完整详情（只读，讨论必须不在教师自己所教班级内）。
    GET /api/discussions/teacher/all/<id>/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        teacher, d_or_resp = _get_teacher_all_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        BrowseHistory.objects.update_or_create(
            user=request.user,
            discussion=d,
            defaults={
                'username': request.user.username,
                'user_type': getattr(request.user, 'user_type', 'student'),
                'browsed_at': timezone.now(),
            },
        )
        disc = _discussion_to_dict(d, teacher_map=None)
        _discussion_detail_add_avatar_urls(request, disc)
        return Response({
            "teacher": {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)},
            "discussion": disc,
        })


class TeacherDiscussionDetailAPIView(APIView):
    """GET 返回某场讨论的完整详情；PATCH 更新教师小组评价/参与者评价与建议。仅负责该讨论所在班级的教师可访问，学生与其他教师不可修改。
    GET /api/discussions/teacher/mine/<id>/
    PATCH /api/discussions/teacher/mine/<id>/  body: { "teacher_group_evaluation": "..." } 或 { "participants": [{ "id", "teacher_evaluation", "teacher_suggestion" }] }
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        BrowseHistory.objects.update_or_create(
            user=request.user,
            discussion=d,
            defaults={
                'username': request.user.username,
                'user_type': getattr(request.user, 'user_type', 'student'),
                'browsed_at': timezone.now(),
            },
        )
        disc = _discussion_to_dict(d, teacher_map=None)
        _discussion_detail_add_avatar_urls(request, disc)
        return Response({
            "teacher": {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)},
            "discussion": disc,
        })

    def patch(self, request, discussion_id):
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        data = request.data if hasattr(request, 'data') else {}
        if not isinstance(data, dict):
            data = {}
        if 'teacher_group_evaluation' in data:
            d.teacher_group_evaluation = data.get('teacher_group_evaluation') or ''
            d.save(update_fields=['teacher_group_evaluation'])
        participants_payload = data.get('participants')
        if isinstance(participants_payload, list):
            valid_ids = {p.pk for p in d.participant_set.all()}
            for item in participants_payload:
                if not isinstance(item, dict):
                    continue
                pid = item.get('id')
                if pid is None:
                    continue
                try:
                    pid = int(pid)
                except (TypeError, ValueError):
                    continue
                if pid not in valid_ids:
                    continue
                part = Participant.objects.filter(pk=pid, discussion=d).first()
                if not part:
                    continue
                if 'teacher_evaluation' in item:
                    part.teacher_evaluation = item.get('teacher_evaluation') or ''
                if 'teacher_suggestion' in item:
                    part.teacher_suggestion = item.get('teacher_suggestion') or ''
                part.save(update_fields=['teacher_evaluation', 'teacher_suggestion'])
        disc = _discussion_to_dict(d, teacher_map=None)
        _discussion_detail_add_avatar_urls(request, disc)
        return Response({
            "teacher": {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)},
            "discussion": disc,
        })


def _apply_browse_history_time_filter(qs, request):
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


def _apply_browse_history_name_filter(qs, request):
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


class BrowseHistoryListAPIView(APIView):
    """当前用户的浏览记录列表，按浏览时间倒序。
    GET /api/discussions/browse-history/
    支持分页：page、page_size（与列表一致）；筛选：days/weeks/months 或 timestamp_after、timestamp_before（按浏览时间），name（讨论主题/教师/参与人模糊）。
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = (
            BrowseHistory.objects
            .filter(user=request.user)
            .select_related('discussion', 'discussion__teacher', 'discussion__school_class')
            .prefetch_related(
                Prefetch(
                    'discussion__participant_set',
                    queryset=Participant.objects.select_related('student').order_by('group_inner_id')
                )
            )
            .order_by('-browsed_at')
        )
        qs = _apply_browse_history_time_filter(qs, request)
        qs = _apply_browse_history_name_filter(qs, request)
        paginator = PageNumberPagination()
        default_size = (getattr(settings, 'REST_FRAMEWORK', None) or {}).get('PAGE_SIZE', 12)
        try:
            n = int(request.query_params.get('limit', default_size))
            if 1 <= n <= 100:
                paginator.page_size = n
            else:
                paginator.page_size = default_size
        except (ValueError, TypeError):
            paginator.page_size = default_size
        page_qs = paginator.paginate_queryset(qs, request)
        results = []
        for h in page_qs:
            d = h.discussion
            teacher_name = getattr(d.teacher, 'teacher_name', None) if d.teacher_id else None
            school_class_name = getattr(getattr(d, 'school_class', None), 'class_name', None)
            participants = [_participant_to_dict(p) for p in d.participant_set.all()]
            results.append({
                "browsed_at": h.browsed_at.isoformat() if h.browsed_at else None,
                "username": h.username or getattr(h.user, 'username', ''),
                "user_type": h.user_type,
                "discussion": {
                    "id": d.id,
                    "subject": d.subject,
                    "timestamp": d.timestamp,
                    "group_id": getattr(d, 'group_id', None),
                    "school_class_id": getattr(getattr(d, 'school_class', None), 'class_id', None),
                    "school_class_name": school_class_name,
                    "teacher_id": getattr(d, 'teacher_id', None),
                    "teacher_name": teacher_name,
                    "participant_count": d.participant_count,
                    "total_utterances": d.total_utterances,
                    "participants": participants,
                },
            })
        return Response({
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        })