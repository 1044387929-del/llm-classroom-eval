"""
流水线任务变更时，失效任务列表 Redis 缓存。
"""
import logging

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from pipeline.models import PipelineTask
from utils.cache_helpers import invalidate_pipeline_tasks_list_for_user

logger = logging.getLogger(__name__)


@receiver(post_save, sender=PipelineTask)
@receiver(post_delete, sender=PipelineTask)
def on_pipeline_task_changed(sender, instance, **kwargs):
    if instance.owner_id:
        invalidate_pipeline_tasks_list_for_user(instance.owner_id)
