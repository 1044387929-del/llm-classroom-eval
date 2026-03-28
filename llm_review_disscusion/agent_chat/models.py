"""
智能对话（教师助手等）会话与消息存储。
每个登录用户可拥有多条会话；会话下有多条消息，支持「新会话」与历史留档。
"""
import uuid

from django.conf import settings
from django.db import models


class AgentChatSession(models.Model):
    """
    一条对话会话（线程）。
    与主流聊天产品一致：用户维度隔离，可按更新时间列出、可归档。
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name='会话ID',
        db_comment='会话 UUID，用于 API 路径',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='agent_chat_sessions',
        verbose_name='用户',
        db_comment='所属用户',
    )
    title = models.CharField(
        max_length=200,
        default='新对话',
        blank=True,
        verbose_name='标题',
        help_text='可由首条消息或用户编辑生成',
        db_comment='会话标题',
    )
    title_user_defined = models.BooleanField(
        default=False,
        verbose_name='标题为用户自定义',
        help_text='为 True 时服务端不再自动改写标题',
        db_comment='用户是否手动改过标题',
    )
    is_archived = models.BooleanField(
        default=False,
        verbose_name='已归档',
        help_text='归档后可在列表中默认隐藏',
        db_comment='是否归档',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间', db_comment='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间', db_comment='最后活动时间')

    class Meta:
        db_table = 'agent_chat_sessions'
        verbose_name = '智能对话会话'
        verbose_name_plural = '智能对话会话'
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', '-updated_at'], name='ac_sess_usr_upd_idx'),
            models.Index(fields=['user', 'is_archived'], name='ac_sess_usr_arch_idx'),
        ]

    def __str__(self):
        return f'{self.title or "新对话"} ({self.id})'


class AgentChatMessage(models.Model):
    """会话中的一条消息（用户 / 助手 / 系统）。"""

    ROLE_USER = 'user'
    ROLE_ASSISTANT = 'assistant'
    ROLE_SYSTEM = 'system'

    ROLE_CHOICES = [
        (ROLE_USER, '用户'),
        (ROLE_ASSISTANT, '助手'),
        (ROLE_SYSTEM, '系统'),
    ]

    session = models.ForeignKey(
        AgentChatSession,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='会话',
        db_comment='所属会话',
    )
    role = models.CharField(
        max_length=16,
        choices=ROLE_CHOICES,
        verbose_name='角色',
        db_comment='user / assistant / system',
    )
    content = models.TextField(verbose_name='内容', db_comment='消息正文')
    metadata = models.JSONField(
        null=True,
        blank=True,
        verbose_name='元数据',
        help_text='可选：模型名、token、工具调用等',
        db_comment='扩展 JSON',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间', db_comment='创建时间')

    class Meta:
        db_table = 'agent_chat_messages'
        verbose_name = '智能对话消息'
        verbose_name_plural = '智能对话消息'
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['session', 'created_at'], name='ac_msg_sess_crt_idx'),
        ]

    def __str__(self):
        preview = (self.content or '')[:40]
        return f'[{self.get_role_display()}] {preview}'
