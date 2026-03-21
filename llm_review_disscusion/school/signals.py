"""
班级/学生/声纹变更时，失效流水线相关 Redis 缓存。
"""
import logging

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from school.models import ClassTeacher, Student, StudentVoiceProfile
from utils.cache_helpers import (
    invalidate_pipeline_options_for_class,
    invalidate_pipeline_group_members_for_peers,
    invalidate_pipeline_live_ws_for_group,
)

logger = logging.getLogger(__name__)


@receiver(post_save, sender=ClassTeacher)
@receiver(post_delete, sender=ClassTeacher)
def on_class_teacher_changed(sender, instance, **kwargs):
    """科目/教师映射变更 → 流水线表单下拉缓存。"""
    cid = getattr(instance, 'school_class_id', None)
    if cid:
        invalidate_pipeline_options_for_class(cid)


@receiver(post_save, sender=StudentVoiceProfile)
@receiver(post_delete, sender=StudentVoiceProfile)
def on_voice_profile_changed(sender, instance, **kwargs):
    """声纹变更 → 同组成员列表、同组用户 live-ws 缓存。"""
    try:
        st = Student.objects.filter(student_id=instance.student_id).first()
        if st and st.school_class_id is not None and st.group_id is not None:
            invalidate_pipeline_group_members_for_peers(st.school_class_id, st.group_id)
            invalidate_pipeline_live_ws_for_group(st.school_class_id, st.group_id)
    except Exception as e:
        logger.warning("on_voice_profile_changed: %s", e)


@receiver(post_save, sender=Student)
@receiver(post_delete, sender=Student)
def on_student_changed(sender, instance, **kwargs):
    """姓名/小组等变更 → 同组缓存。"""
    try:
        if instance.school_class_id is not None and instance.group_id is not None:
            invalidate_pipeline_group_members_for_peers(instance.school_class_id, instance.group_id)
    except Exception as e:
        logger.warning("on_student_changed: %s", e)
