import json
import logging

from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin, UpdateModelMixin
from rest_framework.decorators import action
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


def _segment_student(student):
    return {"student_id": student.student_id, "student_name": getattr(student, "student_name", None)}


def _segment_teacher(teacher):
    return {"teacher_id": teacher.teacher_id, "teacher_name": getattr(teacher, "teacher_name", None)}


def _discussion_list_response(request, segment_key, segment_val, cache_key_fn, get_ids_fn, get_qs_fn, empty_ids_means_empty=True, list_error=None):
    """通用讨论列表响应：含 segment、分页、筛选。list_error: 列表查询异常时的错误码，默认 StudentError.STUDENT_MINE_LIST。"""
    cache_key = cache_key_fn(request.user.username, request)
    cached = _cache_get(cache_key)
    if cached is not None:
        return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
    try:
        discussion_ids = get_ids_fn()
    except DatabaseError as e:
        logger.exception("discussion_ids query failed")
        return _err_code(*DiscussionError.DISCUSSION_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
    if empty_ids_means_empty and not discussion_ids:
        data = {
            segment_key: segment_val,
            "count": 0, "total_pages": 0, "current_page": 1,
            "page_size": getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12),
            "next": None, "previous": None, "results": [],
        }
        _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_LIST_TTL)
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)
    try:
        qs = get_qs_fn(discussion_ids)
        qs = _apply_participant_filter(qs, request)
        qs = _apply_time_filter(qs, request)
        paginator = PageNumberPagination()
        paginator.page_size = getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 12)
        page_qs = paginator.paginate_queryset(qs, request)
        avatar_cache = build_avatar_cache_for_discussions(request, page_qs)
        results = [DiscussionListSerializer(d, context={'request': request, 'avatar_cache': avatar_cache}).data for d in page_qs]
    except DatabaseError as e:
        logger.exception("list query failed")
        return _err_code(*DiscussionError.DISCUSSION_LIST, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
    except Exception as e:
        logger.exception("unexpected error")
        err = list_error or StudentError.STUDENT_MINE_LIST
        return _err_code(*err, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail_override=f"服务器内部错误：{str(e)}")
    data = {
        segment_key: segment_val,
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


def _discussion_detail_response(request, discussion_id, segment_key, segment_val, cache_key_fn, get_d_fn, detail_error=None):
    """通用讨论详情响应：含 segment、discussion、浏览记录。detail_error: 序列化失败时的错误码。"""
    d = get_d_fn()
    if isinstance(d, Response):
        return d
    cache_key = cache_key_fn(discussion_id)
    cached = _cache_get(cache_key)
    if cached is not None:
        return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
    try:
        BrowseHistory.objects.update_or_create(
            user=request.user, discussion=d,
            defaults={'username': request.user.username, 'user_type': getattr(request.user, 'user_type', 'student'), 'browsed_at': timezone.now()},
        )
        avatar_cache = build_avatar_cache_for_discussions(request, [d])
        disc = DiscussionSerializer(d, context={'request': request, 'avatar_cache': avatar_cache, 'include_utterances': False}).data
    except (DatabaseError, Exception) as e:
        logger.exception("browse history or serialize failed")
        err = detail_error or StudentError.STUDENT_DETAIL
        return _err_code(*err, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail_override=f"保存浏览记录或序列化失败：{str(e)}")
    data = {segment_key: segment_val, "discussion": disc}
    _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_DETAIL_TTL)
    return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


def _utterances_response(request, discussion_id, get_d_fn):
    d = get_d_fn()
    if isinstance(d, Response):
        return d
    cache_key = cache_key_utterances(discussion_id)
    cached = _cache_get(cache_key)
    if cached is not None:
        return HttpResponse(cached, content_type='application/json; charset=utf-8', status=200)
    data = {"utterances": serialize_discussion_utterances(d)}
    _cache_set(cache_key, json.dumps(data, ensure_ascii=False, default=str), CACHE_UTTERANCES_TTL)
    return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)


class StudentDiscussionViewSet(ListModelMixin, RetrieveModelMixin, GenericViewSet):
    """学生参与讨论：list / retrieve / utterances。GET /api/discussions/student/mine/"""
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    lookup_url_kwarg = 'discussion_id'

    def get_queryset(self):
        try:
            student = Student.objects.get(student_id=self.request.user.username)
        except Student.DoesNotExist:
            return Discussion.objects.none()
        ids = list(Discussion.objects.filter(participant__student__student_id=student.student_id).distinct().values_list('id', flat=True))
        return Discussion.objects.filter(id__in=ids).select_related('teacher', 'school_class').prefetch_related(
            Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
        ).order_by('-timestamp')

    def list(self, request, *args, **kwargs):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return _err_code(*StudentError.STUDENT_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN, detail_override="当前账号不是学生或学号不存在，无法查询讨论列表。")
        def get_ids():
            return list(Discussion.objects.filter(participant__student__student_id=student.student_id).distinct().values_list('id', flat=True))
        def get_qs(ids):
            return (
                Discussion.objects.filter(id__in=ids)
                .select_related('teacher', 'school_class')
                .prefetch_related(Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id')))
                .order_by('-timestamp')
            )
        return _discussion_list_response(
            request, "student", _segment_student(student), cache_key_student_list, get_ids, get_qs
        )

    def retrieve(self, request, *args, **kwargs):
        discussion_id = kwargs.get('discussion_id', kwargs.get('pk'))
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return _err_code(*StudentError.STUDENT_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN)
        def get_d():
            try:
                if not Discussion.objects.filter(id=discussion_id, participant__student__student_id=student.student_id).exists():
                    return _err_code(*DiscussionError.DISCUSSION_NOT_PARTICIPATED, status_code=status.HTTP_404_NOT_FOUND)
            except DatabaseError:
                return _err_code(*DiscussionError.DISCUSSION_CHECK, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            try:
                d = Discussion.objects.filter(id=discussion_id).select_related('teacher', 'school_class').prefetch_related(
                    Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                    Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id')),
                ).first()
            except DatabaseError:
                return _err_code(*DiscussionError.DISCUSSION_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail_override="加载讨论详情失败。")
            return d or _err_code(*DiscussionError.DISCUSSION_NOT_FOUND, status_code=status.HTTP_404_NOT_FOUND)
        return _discussion_detail_response(
            request, discussion_id, "student", _segment_student(student), cache_key_detail_student, get_d
        )

    @action(detail=True, methods=['get'], url_path='utterances')
    def utterances(self, request, discussion_id=None):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return _err_code(*StudentError.STUDENT_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN)
        def get_d():
            try:
                if not Discussion.objects.filter(id=discussion_id, participant__student__student_id=student.student_id).exists():
                    return _err_code(*DiscussionError.DISCUSSION_NOT_PARTICIPATED, status_code=status.HTTP_404_NOT_FOUND)
            except DatabaseError:
                return _err_code(*DiscussionError.DISCUSSION_CHECK, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            d = Discussion.objects.filter(id=discussion_id).prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
            ).first()
            return d or _err_code(*DiscussionError.DISCUSSION_NOT_FOUND, status_code=status.HTTP_404_NOT_FOUND)
        return _utterances_response(request, discussion_id, get_d)


class TeacherMyDiscussionViewSet(ListModelMixin, RetrieveModelMixin, UpdateModelMixin, GenericViewSet):
    """教师所教班级讨论：list / retrieve / partial_update / utterances。GET /api/discussions/teacher/mine/"""
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    lookup_url_kwarg = 'discussion_id'

    def list(self, request, *args, **kwargs):
        try:
            teacher = Teacher.objects.get(teacher_id=request.user.username)
        except Teacher.DoesNotExist:
            return _err_code(*TeacherError.TEACHER_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN, detail_override="当前账号不是教师或工号不存在，无法查询讨论列表。")
        try:
            class_ids = list(ClassTeacher.objects.filter(teacher__teacher_id=teacher.teacher_id).values_list('school_class_id', flat=True).distinct())
        except DatabaseError:
            return _err_code(*TeacherError.TEACHER_CLASS_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        def get_ids():
            return class_ids if class_ids else []
        def get_qs(ids):
            if not ids:
                return Discussion.objects.none()
            return (
                Discussion.objects.filter(school_class__class_id__in=ids)
                .select_related('teacher', 'school_class')
                .prefetch_related(Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id')))
                .order_by('-timestamp')
            )
        return _discussion_list_response(
            request, "teacher", _segment_teacher(teacher), cache_key_teacher_mine_list,
            lambda: class_ids, get_qs, list_error=TeacherError.TEACHER_MINE_LIST,
        )

    def retrieve(self, request, *args, **kwargs):
        discussion_id = kwargs.get('discussion_id', kwargs.get('pk'))
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        def get_d():
            return d_or_resp
        return _discussion_detail_response(
            request, discussion_id, "teacher", _segment_teacher(teacher), cache_key_detail_teacher_mine, get_d,
            detail_error=TeacherError.TEACHER_MINE_DETAIL,
        )

    def partial_update(self, request, *args, **kwargs):
        discussion_id = kwargs.get('discussion_id', kwargs.get('pk'))
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        d = d_or_resp
        try:
            data = request.data if hasattr(request, 'data') else {}
        except Exception:
            return _err_code(*PatchError.PATCH_BAD_BODY, status_code=status.HTTP_400_BAD_REQUEST)
        if not isinstance(data, dict):
            return _err_code(*PatchError.PATCH_INVALID_BODY, status_code=status.HTTP_400_BAD_REQUEST)
        try:
            if 'teacher_group_evaluation' in data:
                d.teacher_group_evaluation = data.get('teacher_group_evaluation') or ''
                d.save(update_fields=['teacher_group_evaluation'])
            for item in (data.get('participants') or []):
                if not isinstance(item, dict):
                    continue
                pid = item.get('id')
                if pid is None:
                    continue
                try:
                    pid = int(pid)
                except (TypeError, ValueError):
                    continue
                part = Participant.objects.filter(pk=pid, discussion=d).first()
                if not part or pid not in {p.pk for p in d.participant_set.all()}:
                    continue
                if 'teacher_evaluation' in item:
                    part.teacher_evaluation = item.get('teacher_evaluation') or ''
                if 'teacher_suggestion' in item:
                    part.teacher_suggestion = item.get('teacher_suggestion') or ''
                part.save(update_fields=['teacher_evaluation', 'teacher_suggestion'])
            avatar_cache = build_avatar_cache_for_discussions(request, [d])
            disc = DiscussionSerializer(d, context={'request': request, 'avatar_cache': avatar_cache, 'include_utterances': False}).data
        except DatabaseError:
            return _err_code(*PatchError.PATCH_SAVE, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail_override="保存评价或序列化失败。")
        except Exception:
            return _err_code(*PatchError.PATCH, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail_override="更新失败。")
        invalidate_discussion(cache, d.id)
        return Response({"teacher": _segment_teacher(teacher), "discussion": disc})

    @action(detail=True, methods=['get'], url_path='utterances')
    def utterances(self, request, discussion_id=None):
        teacher, d_or_resp = _get_teacher_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        def get_d():
            return d_or_resp
        return _utterances_response(request, discussion_id, get_d)


class TeacherAllDiscussionViewSet(ListModelMixin, RetrieveModelMixin, GenericViewSet):
    """教师查看非自己所教班级讨论：list / retrieve / utterances。GET /api/discussions/teacher/all/"""
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    lookup_url_kwarg = 'discussion_id'

    def list(self, request, *args, **kwargs):
        try:
            teacher = Teacher.objects.get(teacher_id=request.user.username)
        except Teacher.DoesNotExist:
            return _err_code(*TeacherError.TEACHER_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN, detail_override="当前账号不是教师或工号不存在，无法查询讨论列表。")
        try:
            class_ids = list(ClassTeacher.objects.filter(teacher__teacher_id=teacher.teacher_id).values_list('school_class_id', flat=True).distinct())
        except DatabaseError:
            return _err_code(*TeacherError.TEACHER_CLASS_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        def get_ids():
            return class_ids
        def get_qs(ids):
            return (
                Discussion.objects.exclude(school_class__class_id__in=ids)
                .select_related('teacher', 'school_class')
                .prefetch_related(Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id')))
                .order_by('-timestamp')
            )
        return _discussion_list_response(
            request, "teacher", _segment_teacher(teacher), cache_key_teacher_all_list, get_ids, get_qs,
            empty_ids_means_empty=False, list_error=TeacherError.TEACHER_ALL_LIST,
        )

    def retrieve(self, request, *args, **kwargs):
        discussion_id = kwargs.get('discussion_id', kwargs.get('pk'))
        teacher, d_or_resp = _get_teacher_all_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        def get_d():
            return d_or_resp
        return _discussion_detail_response(
            request, discussion_id, "teacher", _segment_teacher(teacher), cache_key_detail_teacher_all, get_d,
            detail_error=TeacherError.TEACHER_ALL_DETAIL,
        )

    @action(detail=True, methods=['get'], url_path='utterances')
    def utterances(self, request, discussion_id=None):
        teacher, d_or_resp = _get_teacher_all_discussion_or_403_404(request, discussion_id)
        if teacher is None:
            return d_or_resp
        def get_d():
            return d_or_resp
        return _utterances_response(request, discussion_id, get_d)


class BrowseHistoryListAPIView(APIView):
    """当前用户的浏览记录列表，按浏览时间倒序。
    GET /api/discussions/browse-history/
    支持分页：page、page_size（与列表一致）；筛选：days/weeks/months 或 timestamp_after、timestamp_before（按浏览时间），name（讨论主题/教师/参与人模糊）。
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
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
        return HttpResponse(json.dumps(data, ensure_ascii=False, default=str), content_type='application/json; charset=utf-8', status=200)