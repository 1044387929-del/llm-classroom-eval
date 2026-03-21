"""
讨论相关模型变更时，统一失效 Redis 缓存，保证 MySQL 与 Redis 数据一致。
@author: hanfengwu
@date: 2026-03-21
"""
import logging

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache

from utils.cache_helpers import (
    invalidate_discussion,
    invalidate_list_caches_for_student,
    invalidate_list_caches_for_teacher,
    invalidate_browse_history_for_user,
    invalidate_pipeline_options_for_class,
)

from .models import Discussion, Participant, Utterance, BrowseHistory

logger = logging.getLogger(__name__)


def _invalidate_list_caches_for_discussion(discussion):
    """讨论变更时，失效相关学生与教师的列表缓存。"""
    try:
        # 参与该讨论的学生
        for p in discussion.participant_set.values_list('student_id', flat=True).distinct():
            if p:
                invalidate_list_caches_for_student(p)
        # 负责该班级的教师
        if discussion.school_class_id:
            from school.models import ClassTeacher
            teacher_ids = ClassTeacher.objects.filter(
                school_class=discussion.school_class
            ).values_list('teacher_id', flat=True).distinct()
            for tid in teacher_ids:
                if tid:
                    invalidate_list_caches_for_teacher(tid)
    except Exception as e:
        logger.warning("invalidate_list_caches_for_discussion failed: %s", e)


def _invalidate_pipeline_options_for_discussion(instance):
    """讨论增删改 → 流水线表单下拉（该班讨论列表）。"""
    if not instance.school_class_id:
        return
    try:
        from school.models import Class
        sc = getattr(instance, 'school_class', None)
        if sc is None:
            sc = Class.objects.filter(pk=instance.school_class_id).first()
        if sc and sc.class_id:
            invalidate_pipeline_options_for_class(sc.class_id)
    except Exception as e:
        logger.warning("_invalidate_pipeline_options_for_discussion failed: %s", e)


# 这个装饰器用于在 Discussion 模型保存或删除时，
# 失效讨论详情与发言缓存，并失效相关学生与教师的列表缓存。
@receiver(post_save, sender=Discussion)
@receiver(post_delete, sender=Discussion)
def on_discussion_changed(sender, instance, **kwargs):
    invalidate_discussion(cache, instance.id)
    _invalidate_list_caches_for_discussion(instance)
    _invalidate_pipeline_options_for_discussion(instance)


@receiver(post_save, sender=Participant)
@receiver(post_delete, sender=Participant)
def on_participant_changed(sender, instance, **kwargs):
    try:
        invalidate_discussion(cache, instance.discussion_id)
        if instance.student_id:
            invalidate_list_caches_for_student(instance.student_id)
        discussion = getattr(instance, 'discussion', None)
        if discussion is None and instance.discussion_id:
            try:
                discussion = Discussion.objects.get(id=instance.discussion_id)
            except Discussion.DoesNotExist:
                pass
        if discussion and discussion.school_class_id:
            from school.models import ClassTeacher
            for tid in ClassTeacher.objects.filter(
                school_class=discussion.school_class
            ).values_list('teacher_id', flat=True).distinct():
                if tid:
                    invalidate_list_caches_for_teacher(tid)
    except Exception as e:
        logger.warning("on_participant_changed failed: %s", e)


@receiver(post_save, sender=Utterance)
@receiver(post_delete, sender=Utterance)
def on_utterance_changed(sender, instance, **kwargs):
    try:
        if instance.discussion_id:
            invalidate_discussion(cache, instance.discussion_id)
    except Exception as e:
        logger.warning("on_utterance_changed failed: %s", e)


@receiver(post_save, sender=BrowseHistory)
@receiver(post_delete, sender=BrowseHistory)
def on_browse_history_changed(sender, instance, **kwargs):
    try:
        username = getattr(instance, 'username', None) or (getattr(instance, 'user', None) and getattr(instance.user, 'username', None))
        if username:
            invalidate_browse_history_for_user(username)
    except Exception as e:
        logger.warning("on_browse_history_changed failed: %s", e)
