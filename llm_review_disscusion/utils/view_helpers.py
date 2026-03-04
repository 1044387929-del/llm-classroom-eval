"""教师权限与讨论对象获取辅助，供 views 调用。返回 (teacher, d) 或 (None, Response)。"""
import logging

from django.db import DatabaseError
from django.db.models import Prefetch
from rest_framework import status

from school.models import Teacher, ClassTeacher
from discussions.models import Discussion, Utterance, Participant
# from utils.errors import 
from utils.errors import TeacherError, DiscussionError, err_response_from_code

logger = logging.getLogger(__name__)


def get_teacher_discussion_or_403_404(request, discussion_id):
    """仅负责该讨论所在班级的教师可访问。返回 (teacher, d) 或 (None, Response)。学生/非教师 403，未负责该讨论 404。"""
    try:
        teacher = Teacher.objects.get(teacher_id=request.user.username)
    except Teacher.DoesNotExist:
        return None, err_response_from_code(
            *TeacherError.TEACHER_NOT_FOUND,
            status_code=status.HTTP_403_FORBIDDEN,
            detail_override="当前账号不是教师或工号不存在，无法修改评价。",
        )
    try:
        class_ids = list(
            ClassTeacher.objects
            .filter(teacher__teacher_id=teacher.teacher_id)
            .values_list('school_class_id', flat=True)
            .distinct()
        )
    except DatabaseError:
        logger.exception("get_teacher_discussion: class_ids query failed")
        return None, err_response_from_code(*TeacherError.TEACHER_CLASS_QUERY, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
    if not class_ids:
        return None, err_response_from_code(*TeacherError.TEACHER_NO_CLASS, status_code=status.HTTP_404_NOT_FOUND)
    try:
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
    except DatabaseError:
        logger.exception("get_teacher_discussion: discussion query failed")
        return None, err_response_from_code(
            *DiscussionError.DISCUSSION_QUERY,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail_override="加载讨论失败。",
        )
    if not d:
        return None, err_response_from_code(*DiscussionError.DISCUSSION_NOT_OWNED, status_code=status.HTTP_404_NOT_FOUND)
    return teacher, d


def get_teacher_all_discussion_or_403_404(request, discussion_id):
    """讨论必须不在教师自己所教班级内。返回 (teacher, d) 或 (None, Response)。"""
    try:
        teacher = Teacher.objects.get(teacher_id=request.user.username)
    except Teacher.DoesNotExist:
        return None, err_response_from_code(*TeacherError.TEACHER_NOT_FOUND, status_code=status.HTTP_403_FORBIDDEN)
    try:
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
    except DatabaseError:
        logger.exception("get_teacher_all_discussion: query failed")
        return None, err_response_from_code(
            *DiscussionError.DISCUSSION_QUERY,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail_override="加载讨论失败。",
        )
    if not d:
        return None, err_response_from_code(*DiscussionError.DISCUSSION_NOT_ALL, status_code=status.HTTP_404_NOT_FOUND)
    return teacher, d
