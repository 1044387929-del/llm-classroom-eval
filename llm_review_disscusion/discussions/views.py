import json
import logging

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.pagination import PageNumberPagination

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError
from django.db.models import Prefetch
from django.http import HttpResponse
from django.utils import timezone

from utils.cache_helpers import (
    cache_key_student_list,
    cache_key_teacher_mine_list,
    cache_key_teacher_all_list,
    cache_key_detail_student,
    cache_key_detail_teacher_mine,
    cache_key_detail_teacher_all,
    cache_key_utterances,
    cache_key_browse_history,
    invalidate_discussion,
    CACHE_LIST_TTL,
    CACHE_DETAIL_TTL,
    CACHE_UTTERANCES_TTL,
    CACHE_BROWSE_TTL,
)

from discussions.models import Discussion, Utterance, Participant, BrowseHistory
from discussions.serializers import (
    DiscussionSerializer,
    DiscussionListSerializer,
    ParticipantSerializer,
    build_avatar_cache_for_discussions,
    serialize_discussion_utterances,
)
from utils.query_helpers import (
    apply_time_filter as _apply_time_filter,
    apply_participant_filter as _apply_participant_filter,
    apply_browse_history_time_filter as _apply_browse_history_time_filter,
    apply_browse_history_name_filter as _apply_browse_history_name_filter,
)
from utils.view_helpers import (
    get_teacher_discussion_or_403_404 as _get_teacher_discussion_or_403_404,
    get_teacher_all_discussion_or_403_404 as _get_teacher_all_discussion_or_403_404,
)
from school.models import Student, Teacher, ClassTeacher
from utils.errors import err_response_from_code as _err_code
from utils.errors import (
    StudentError,
    TeacherError,
    DiscussionError,
    PatchError,
    BrowseHistoryError,
)

logger = logging.getLogger(__name__)


def _cache_get(key):
    try:
        return cache.get(key)
    except Exception:
        return None


def _cache_set(key, value, timeout):
    try:
        cache.set(key, value, timeout)
    except Exception:
        pass


class StudentMyDiscussionsAPIView(APIView):
    """学生登录后，先查参与的讨论 id，再用 id 在 Discussion 模型里查完整信息返回。
    GET /api/discussions/student/mine/
    返回含 student 段（与教师 API 的 teacher 段对称）。
    """
    # 权限控制：仅学生可访问
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return _err_code(
                *StudentError.STUDENT_NOT_FOUND,
                status_code=status.HTTP_403_FORBIDDEN,
                detail_override="当前账号不是学生或学号不存在，无法查询讨论列表。",
            )
        student_segment = {
            "student_id": student.student_id,
            "student_name": getattr(student, "student_name", None),
        }
        cache_key = cache_key_student_list(request.user.username, request)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
            discussion_ids = list(
                Discussion.objects
                .filter(participant__student__student_id=student.student_id)
                .distinct()
                .values_list('id', flat=True)
            )
        except DatabaseError as e:
            logger.exception("StudentMyDiscussions: discussion_ids query failed")
            return _err_code(
                *DiscussionError.DISCUSSION_QUERY,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override="查询讨论列表失败，请稍后重试。",
            )
        if not discussion_ids:
            data = {
                "student": student_segment,
                "count": 0,
                "total_pages": 0,
                "current_page": 1,
                "page_size": getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12),
                "next": None,
                "previous": None,
                "results": [],
            }
            _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_LIST_TTL)
            return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)
        try:
            qs = (
                Discussion.objects
                .filter(id__in=discussion_ids)
                .select_related('teacher', 'school_class')
                .prefetch_related(
                    Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
                )
                .order_by('-timestamp')
            )
            qs = _apply_participant_filter(qs, request)
            qs = _apply_time_filter(qs, request)
            paginator = PageNumberPagination()
            paginator.page_size = getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12)
            page_qs = paginator.paginate_queryset(qs, request)
            avatar_cache = build_avatar_cache_for_discussions(request, page_qs)
            results = [
                DiscussionListSerializer(d, context={'request': request, 'avatar_cache': avatar_cache}).data
                for d in page_qs
            ]
        except DatabaseError as e:
            logger.exception("StudentMyDiscussions: list query or serialize failed")
            return _err_code(
                *DiscussionError.DISCUSSION_LIST,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as e:
            logger.exception("StudentMyDiscussions: unexpected error")
            return _err_code(
                *StudentError.STUDENT_MINE_LIST,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"服务器内部错误：{str(e)}",
            )
        data = {
            "student": student_segment,
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_LIST_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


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
            return _err_code(*StudentError.STUDENT_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN)
        student_segment = {
            "student_id": student.student_id,
            "student_name": getattr(student, "student_name", None),
        }
        try:
            participated = Discussion.objects.filter(
                id=discussion_id,
                participant__student__student_id=student.student_id
            ).exists()
        except DatabaseError as e:
            logger.exception("StudentDiscussionDetail: participated check failed")
            return _err_code(*DiscussionError.DISCUSSION_CHECK, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        if not participated:
            return _err_code(*DiscussionError.DISCUSSION_NOT_PARTICIPATED, status_code=status.HTTP_404_NOT_FOUND)
        try:
            qs = (
                Discussion.objects
                .filter(id=discussion_id)
                .select_related('teacher', 'school_class')
                .prefetch_related(
                    Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                    Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
                )
            )
            d = qs.first()
        except DatabaseError as e:
            logger.exception("StudentDiscussionDetail: discussion query failed")
            return _err_code(
                *DiscussionError.DISCUSSION_QUERY,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override="加载讨论详情失败。",
            )
        if not d:
            return _err_code(*DiscussionError.DISCUSSION_NOT_FOUND, status_code=status.HTTP_404_NOT_FOUND)
        cache_key = cache_key_detail_student(discussion_id)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
            BrowseHistory.objects.update_or_create(
                user=request.user,
                discussion=d,
                defaults={
                    'username': request.user.username,
                    'user_type': getattr(request.user, 'user_type', 'student'),
                    'browsed_at': timezone.now(),
                },
            )
            avatar_cache = build_avatar_cache_for_discussions(request, [d])
            disc = DiscussionSerializer(
                d,
                context={'request': request, 'avatar_cache': avatar_cache, 'include_utterances': False},
            ).data
        except (DatabaseError, Exception) as e:
            logger.exception("StudentDiscussionDetail: browse history or serialize failed")
            return _err_code(
                *StudentError.STUDENT_DETAIL,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"保存浏览记录或序列化失败：{str(e)}",
            )
        data = {"student": student_segment, "discussion": disc}
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_DETAIL_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


class TeacherMyDiscussionsAPIView(APIView):
    """教师登录后，用教师 id 锁定所教班级（ClassTeacher），再按班级 id 查该班级所有讨论。
    GET /api/discussions/teacher/mine/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            teacher = Teacher.objects.get(teacher_id=request.user.username)
        except Teacher.DoesNotExist:
            return _err_code(
                *TeacherError.TEACHER_NOT_FOUND,
                status_code=status.HTTP_403_FORBIDDEN,
                detail_override="当前账号不是教师或工号不存在，无法查询讨论列表。",
            )
        teacher_segment = {
            "teacher_id": teacher.teacher_id,
            "teacher_name": getattr(teacher, "teacher_name", None),
        }
        cache_key = cache_key_teacher_mine_list(request.user.username, request)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
            class_ids = list(
                ClassTeacher.objects
                .filter(teacher__teacher_id=teacher.teacher_id)
                .values_list('school_class_id', flat=True)
                .distinct()
            )
        except DatabaseError as e:
            logger.exception("TeacherMyDiscussions: class_ids query failed")
            return _err_code(*TeacherError.TEACHER_CLASS_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        if not class_ids:
            data = {
                "teacher": teacher_segment,
                "count": 0,
                "total_pages": 0,
                "current_page": 1,
                "page_size": getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12),
                "next": None,
                "previous": None,
                "results": [],
            }
            _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_LIST_TTL)
            return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)
        try:
            qs = (
                Discussion.objects
                .filter(school_class__class_id__in=class_ids)
                .select_related('teacher', 'school_class')
                .prefetch_related(
                    Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
                )
                .order_by('-timestamp')
            )
            qs = _apply_participant_filter(qs, request)
            qs = _apply_time_filter(qs, request)
            paginator = PageNumberPagination()
            paginator.page_size = getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12)
            page_qs = paginator.paginate_queryset(qs, request)
            avatar_cache = build_avatar_cache_for_discussions(request, page_qs)
            results = [
                DiscussionListSerializer(d, context={'request': request, 'avatar_cache': avatar_cache}).data
                for d in page_qs
            ]
        except (DatabaseError, Exception) as e:
            logger.exception("TeacherMyDiscussions: list query or serialize failed")
            return _err_code(
                *TeacherError.TEACHER_MINE_LIST,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"加载讨论列表失败：{str(e)}",
            )
        data = {
            "teacher": teacher_segment,
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_LIST_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


class TeacherAllDiscussionsAPIView(APIView):
    """教师：查看所有其他讨论（非自己所教班级的讨论）分页列表。
    GET /api/discussions/teacher/all/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            teacher = Teacher.objects.get(teacher_id=request.user.username)
        except Teacher.DoesNotExist:
            return _err_code(
                *TeacherError.TEACHER_NOT_FOUND,
                status_code=status.HTTP_403_FORBIDDEN,
                detail_override="当前账号不是教师或工号不存在，无法查询讨论列表。",
            )
        teacher_segment = {
            "teacher_id": teacher.teacher_id,
            "teacher_name": getattr(teacher, "teacher_name", None),
        }
        cache_key = cache_key_teacher_all_list(request.user.username, request)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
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
                    Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
                )
                .order_by('-timestamp')
            )
            qs = _apply_participant_filter(qs, request)
            qs = _apply_time_filter(qs, request)
            paginator = PageNumberPagination()
            paginator.page_size = (getattr(settings, 'REST_FRAMEWORK', None) or {}).get('PAGE_SIZE', 12)
            page_qs = paginator.paginate_queryset(qs, request)
            avatar_cache = build_avatar_cache_for_discussions(request, page_qs)
            results = [
                DiscussionListSerializer(d, context={'request': request, 'avatar_cache': avatar_cache}).data
                for d in page_qs
            ]
        except (DatabaseError, Exception) as e:
            logger.exception("TeacherAllDiscussions: list query or serialize failed")
            return _err_code(
                *TeacherError.TEACHER_ALL_LIST,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"加载讨论列表失败：{str(e)}",
            )
        data = {
            "teacher": teacher_segment,
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_LIST_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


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
        cache_key = cache_key_detail_teacher_all(discussion_id)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
            BrowseHistory.objects.update_or_create(
                user=request.user,
                discussion=d,
                defaults={
                    'username': request.user.username,
                    'user_type': getattr(request.user, 'user_type', 'student'),
                    'browsed_at': timezone.now(),
                },
            )
            avatar_cache = build_avatar_cache_for_discussions(request, [d])
            disc = DiscussionSerializer(
                d,
                context={'request': request, 'avatar_cache': avatar_cache, 'include_utterances': False},
            ).data
        except (DatabaseError, Exception) as e:
            logger.exception("TeacherAllDiscussionDetail: browse history or serialize failed")
            return _err_code(
                *TeacherError.TEACHER_ALL_DETAIL,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"保存浏览记录或序列化失败：{str(e)}",
            )
        data = {
            "teacher": {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)},
            "discussion": disc,
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_DETAIL_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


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
        cache_key = cache_key_detail_teacher_mine(discussion_id)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
            BrowseHistory.objects.update_or_create(
                user=request.user,
                discussion=d,
                defaults={
                    'username': request.user.username,
                    'user_type': getattr(request.user, 'user_type', 'student'),
                    'browsed_at': timezone.now(),
                },
            )
            avatar_cache = build_avatar_cache_for_discussions(request, [d])
            disc = DiscussionSerializer(
                d,
                context={'request': request, 'avatar_cache': avatar_cache, 'include_utterances': False},
            ).data
        except (DatabaseError, Exception) as e:
            logger.exception("TeacherDiscussionDetail GET: browse history or serialize failed")
            return _err_code(
                *TeacherError.TEACHER_MINE_DETAIL,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"保存浏览记录或序列化失败：{str(e)}",
            )
        data = {
            "teacher": {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)},
            "discussion": disc,
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_DETAIL_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)

    def patch(self, request, discussion_id):
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        try:
            data = request.data if hasattr(request, 'data') else {}
        except Exception as e:
            logger.warning("TeacherDiscussionDetail PATCH: request.data read failed: %s", e)
            return _err_code(*PatchError.PATCH_BAD_BODY, status_code=status.HTTP_400_BAD_REQUEST)
        if not isinstance(data, dict):
            return _err_code(*PatchError.PATCH_INVALID_BODY, status_code=status.HTTP_400_BAD_REQUEST)
        try:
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
            avatar_cache = build_avatar_cache_for_discussions(request, [d])
            disc = DiscussionSerializer(
                d,
                context={'request': request, 'avatar_cache': avatar_cache, 'include_utterances': False},
            ).data
        except DatabaseError as e:
            logger.exception("TeacherDiscussionDetail PATCH: save or serialize failed")
            return _err_code(
                *PatchError.PATCH_SAVE,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"保存评价或序列化失败：{str(e)}",
            )
        except Exception as e:
            logger.exception("TeacherDiscussionDetail PATCH: unexpected error")
            return _err_code(
                *PatchError.PATCH,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"更新失败：{str(e)}",
            )
        invalidate_discussion(cache, d.id)
        return Response({
            "teacher": {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)},
            "discussion": disc,
        })


class BrowseHistoryListAPIView(APIView):
    """当前用户的浏览记录列表，按浏览时间倒序。
    GET /api/discussions/browse-history/
    支持分页：page、page_size（与列表一致）；筛选：days/weeks/months 或 timestamp_after、timestamp_before（按浏览时间），name（讨论主题/教师/参与人模糊）。
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cache_key = cache_key_browse_history(request.user.username, request)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        try:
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
            avatar_cache = build_avatar_cache_for_discussions(request, [h.discussion for h in page_qs])
            results = []
            for h in page_qs:
                d = h.discussion
                participants = ParticipantSerializer(
                    d.participant_set.all(),
                    many=True,
                    context={'request': request, 'avatar_cache': avatar_cache},
                ).data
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
                        "school_class_name": getattr(getattr(d, 'school_class', None), 'class_name', None),
                        "teacher_id": getattr(d, 'teacher_id', None),
                        "teacher_name": getattr(d.teacher, 'teacher_name', None) if d.teacher_id else None,
                        "participant_count": d.participant_count,
                        "total_utterances": d.total_utterances,
                        "participants": participants,
                    },
                })
        except DatabaseError as e:
            logger.exception("BrowseHistoryList: query failed")
            return _err_code(*BrowseHistoryError.BROWSE_HISTORY_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            logger.exception("BrowseHistoryList: unexpected error")
            return _err_code(
                *BrowseHistoryError.BROWSE_HISTORY,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail_override=f"加载浏览历史失败：{str(e)}",
            )
        data = {
            "count": paginator.page.paginator.count,
            "total_pages": paginator.page.paginator.num_pages,
            "current_page": paginator.page.number,
            "page_size": paginator.page_size,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": results,
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_BROWSE_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


class StudentDiscussionUtterancesAPIView(APIView):
    """GET 返回该场讨论的发言列表，用于详情页懒加载。GET /api/discussions/student/mine/<id>/utterances/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return _err_code(*StudentError.STUDENT_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN)
        try:
            participated = Discussion.objects.filter(
                id=discussion_id,
                participant__student__student_id=student.student_id
            ).exists()
        except DatabaseError:
            return _err_code(*DiscussionError.DISCUSSION_CHECK, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        if not participated:
            return _err_code(*DiscussionError.DISCUSSION_NOT_PARTICIPATED, status_code=status.HTTP_404_NOT_FOUND)
        try:
            d = (
                Discussion.objects
                .filter(id=discussion_id)
                .prefetch_related(Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')))
                .first()
            )
        except DatabaseError:
            return _err_code(*DiscussionError.DISCUSSION_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        if not d:
            return _err_code(*DiscussionError.DISCUSSION_NOT_FOUND, status_code=status.HTTP_404_NOT_FOUND)
        cache_key = cache_key_utterances(discussion_id)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        data = {"utterances": serialize_discussion_utterances(d)}
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_UTTERANCES_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


class TeacherDiscussionUtterancesAPIView(APIView):
    """GET 返回该场讨论的发言列表，用于详情页懒加载。GET /api/discussions/teacher/mine/<id>/utterances/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        cache_key = cache_key_utterances(discussion_id)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        data = {"utterances": serialize_discussion_utterances(d)}
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_UTTERANCES_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


class TeacherAllDiscussionUtterancesAPIView(APIView):
    """GET 返回该场讨论的发言列表，用于详情页懒加载。GET /api/discussions/teacher/all/<id>/utterances/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        teacher, d_or_resp = _get_teacher_all_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        cache_key = cache_key_utterances(discussion_id)
        cached = _cache_get(cache_key)
        if cached is not None:
            return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
        data = {"utterances": serialize_discussion_utterances(d)}
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_UTTERANCES_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)