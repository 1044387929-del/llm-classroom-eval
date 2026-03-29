"""智能对话：会话 CRUD、消息列表、流式代理与落库。"""
import json
import logging
import time
from typing import Any, Dict, List, Optional

import requests
from django.conf import settings
from django.db import transaction
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AgentChatMessage, AgentChatSession
from .serializers import (
    AgentChatMessageSerializer,
    AgentChatSessionCreateSerializer,
    AgentChatSessionSerializer,
    AgentChatSessionUpdateSerializer,
)

logger = logging.getLogger(__name__)

DEFAULT_SESSION_TITLE = '新对话'
# 若 Kamiu Agent 提供「根据首轮对话生成短标题」的 HTTP 接口，设置环境变量 AGENT_SESSION_TITLE_PATH，例如 /api/chat/session_title


class IsTeacher(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and getattr(u, 'user_type', None) == 'teacher')


def _build_history_from_session(session: AgentChatSession) -> List[Dict[str, str]]:
    """当前会话内已有消息（不含即将追加的最新用户句），按时间序转为 Agent 所需的 history。"""
    rows = list(session.messages.order_by('created_at').values_list('role', 'content'))
    return [{'content': c or ''} for _role, c in rows]


def _apply_sse_block(raw_block: str, agg: Dict[str, Any]) -> None:
    """解析一段 SSE 事件文本，累加到聚合器。"""
    for line in raw_block.split('\n'):
        s = line.strip()
        if not s.startswith('data:'):
            continue
        payload = s[5:].strip()
        if not payload:
            continue
        try:
            obj = json.loads(payload)
        except (json.JSONDecodeError, ValueError):
            continue
        t = obj.get('type')
        if t == 'content':
            agg['content'] = (agg.get('content') or '') + (obj.get('content') or '')
        elif t == 'reasoning':
            agg['reasoning'] = (agg.get('reasoning') or '') + (obj.get('content') or '')
        elif t in ('exec', 'exec_result'):
            agg.setdefault('exec_events', []).append(obj)
        elif t == 'done':
            pass


def _assistant_stream_metadata(
    agg: Dict[str, Any],
    body_in: Dict[str, Any],
    stream_error: Optional[str],
    *,
    streaming: bool,
) -> Optional[Dict[str, Any]]:
    """组装助手消息的 metadata；streaming=True 表示尚未结束。"""
    meta: Dict[str, Any] = {}
    if streaming:
        meta['streaming'] = True
    if agg.get('reasoning'):
        meta['reasoning'] = agg['reasoning']
    if agg.get('exec_events'):
        meta['exec_events'] = agg['exec_events']
    if stream_error:
        meta['error'] = stream_error
    if body_in.get('model') is not None:
        meta['model'] = body_in.get('model')
    return meta or None


def _derive_title_from_first_user_message(message: str, max_len: int = 56) -> str:
    """与常见聊天产品一致：用首条用户消息的第一行做标题（截断）。"""
    raw = (message or '').strip()
    if not raw:
        return ''
    first_line = raw.split('\n')[0].strip()
    first_line = ' '.join(first_line.split())
    if not first_line:
        return ''
    if len(first_line) <= max_len:
        return first_line
    return first_line[: max_len - 1] + '…'


def _try_agent_suggested_title(base_url: str, user_text: str, assistant_text: str) -> str | None:
    """可选：调用 Agent 的标题接口（首轮 user+assistant 生成短标题）。未配置或失败则返回 None。"""
    path = (getattr(settings, 'AGENT_SESSION_TITLE_PATH', None) or '').strip()
    if not path or not base_url:
        return None
    if not path.startswith('/'):
        path = '/' + path
    url = f'{base_url.rstrip("/")}{path}'
    try:
        resp = requests.post(
            url,
            json={
                'user_message': (user_text or '')[:4000],
                'assistant_message': (assistant_text or '')[:4000],
            },
            headers={'Content-Type': 'application/json'},
            timeout=10,
        )
        if resp.status_code != 200:
            return None
        data = resp.json() if resp.content else {}
        t = (data.get('title') or '').strip()
        if not t:
            return None
        return t[:200]
    except (requests.RequestException, ValueError, TypeError) as e:
        logger.debug('可选会话标题接口不可用: %s', e)
        return None


def _maybe_set_session_title_from_first_message(
    session: AgentChatSession, message: str, was_empty: bool
) -> None:
    if not was_empty:
        return
    session.refresh_from_db(fields=['title', 'title_user_defined'])
    if session.title_user_defined:
        return
    title = _derive_title_from_first_user_message(message)
    if not title:
        return
    current = (session.title or '').strip()
    if current and current != DEFAULT_SESSION_TITLE:
        return
    session.title = title
    session.save(update_fields=['title', 'updated_at'])


def _maybe_refine_session_title_after_first_assistant(
    session_id, base_url: str
) -> None:
    """首轮助手回复落库后：在用户未自定义标题时，可尝试用 Agent 生成更贴切的短标题。"""
    try:
        session = AgentChatSession.objects.get(pk=session_id)
    except AgentChatSession.DoesNotExist:
        return
    if session.title_user_defined:
        return
    msgs = list(session.messages.order_by('created_at')[:2])
    if len(msgs) < 2:
        return
    if msgs[0].role != AgentChatMessage.ROLE_USER or msgs[1].role != AgentChatMessage.ROLE_ASSISTANT:
        return
    suggested = _try_agent_suggested_title(
        base_url, msgs[0].content or '', msgs[1].content or ''
    )
    if not suggested:
        return
    updated = AgentChatSession.objects.filter(
        pk=session_id, title_user_defined=False
    ).update(title=suggested, updated_at=timezone.now())
    if updated:
        logger.info('会话 %s 已使用 Agent 生成标题', session_id)


class AgentModelsAPIView(APIView):
    """GET 获取教师助手可用模型列表，仅教师可访问。"""

    permission_classes = [IsAuthenticated, IsTeacher]

    def get(self, request):
        base_url = getattr(settings, 'KAMIU_AGENT_URL', None) or ''
        if not base_url:
            return Response({'models': []}, status=status.HTTP_200_OK)
        try:
            resp = requests.get(f'{base_url}/api/models', timeout=10)
            if resp.status_code == 200:
                return Response(resp.json())
            return Response({'models': []})
        except requests.RequestException as e:
            logger.warning('调用 Agent 模型列表失败: %s', e)
            return Response({'models': []})


class AgentChatSessionViewSet(viewsets.ModelViewSet):
    """教师智能对话会话：列表、创建、详情、部分更新、删除；子资源 messages。"""

    permission_classes = [IsAuthenticated, IsTeacher]
    lookup_field = 'pk'
    pagination_class = None

    def get_queryset(self):
        qs = AgentChatSession.objects.filter(user=self.request.user)
        archived = self.request.query_params.get('archived')
        if archived == 'all':
            pass
        elif archived == '1':
            qs = qs.filter(is_archived=True)
        else:
            qs = qs.filter(is_archived=False)
        return qs.order_by('-updated_at')

    def get_serializer_class(self):
        if self.action == 'create':
            return AgentChatSessionCreateSerializer
        if self.action in ('partial_update', 'update'):
            return AgentChatSessionUpdateSerializer
        return AgentChatSessionSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def perform_destroy(self, instance):
        instance.delete()

    @action(detail=True, methods=['get'], url_path='messages')
    def messages(self, request, pk=None):
        session = self.get_object()
        qs = session.messages.order_by('created_at')
        ser = AgentChatMessageSerializer(qs, many=True)
        return Response(ser.data)


class AgentChatStreamAPIView(APIView):
    """
    POST 流式对话：校验 session、写入用户消息、用数据库组装 history 后代理到 Kamiu Agent；
    流结束后写入助手消息（正文 + metadata：思考、工具事件等）。忽略客户端 history。
    """

    permission_classes = [IsAuthenticated, IsTeacher]

    def post(self, request):
        base_url = (getattr(settings, 'KAMIU_AGENT_URL', None) or '').rstrip('/')
        if not base_url:
            return Response(
                {'error': '教师助手服务未配置（KAMIU_AGENT_URL）'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            body_in = json.loads(request.body.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return Response({'error': '请求体须为 JSON'}, status=status.HTTP_400_BAD_REQUEST)

        session_id = body_in.get('session_id') or body_in.get('sessionId')
        message = (body_in.get('message') or '').strip()
        if not session_id:
            return Response({'error': '缺少 session_id'}, status=status.HTTP_400_BAD_REQUEST)
        if not message:
            return Response({'error': 'message 不能为空'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            session = AgentChatSession.objects.get(pk=session_id, user=request.user)
        except AgentChatSession.DoesNotExist:
            return Response({'error': '会话不存在或无权访问'}, status=status.HTTP_404_NOT_FOUND)

        history = _build_history_from_session(session)
        was_empty = session.messages.count() == 0

        with transaction.atomic():
            AgentChatMessage.objects.create(
                session=session,
                role=AgentChatMessage.ROLE_USER,
                content=message,
            )
            _maybe_set_session_title_from_first_message(session, message, was_empty)

        # 与 Kamiu Agent（FastAPI）约定：message、history 为 [{content}] 按时间序；其余开关与 model 同前。
        forward = {
            'message': message,
            'history': history,
            'teacher_id': body_in.get('teacher_id') or request.user.username,
            'enable_thinking': bool(body_in.get('enable_thinking')),
            'enable_web_search': bool(body_in.get('enable_web_search')),
            'model': body_in.get('model'),
        }
        if getattr(settings, 'AGENT_FORWARD_DJANGO_SESSION_ID', False):
            forward['django_session_id'] = str(session.id)
        payload_bytes = json.dumps(forward, ensure_ascii=False).encode('utf-8')
        url = f'{base_url}/api/chat/stream'

        try:
            upstream = requests.post(
                url,
                data=payload_bytes,
                headers={'Content-Type': 'application/json'},
                stream=True,
                timeout=120,
            )
        except requests.RequestException as e:
            logger.exception('Agent 流式请求失败: %s', e)
            return Response(
                {'error': f'教师助手请求失败：{e}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if upstream.status_code != 200:
            err_text = upstream.text or f'HTTP {upstream.status_code}'
            upstream.close()
            logger.warning('Agent 流式接口非 200: %s', err_text)
            return Response({'error': err_text}, status=status.HTTP_502_BAD_GATEWAY)

        agg: Dict[str, Any] = {'content': '', 'reasoning': '', 'exec_events': []}
        text_buf = ''
        stream_error = None

        # 先插入助手占位行，流式过程中增量 update，便于「聊一点落一点」与中途刷新可见
        assistant_msg = AgentChatMessage.objects.create(
            session=session,
            role=AgentChatMessage.ROLE_ASSISTANT,
            content='',
            metadata={'streaming': True},
        )
        assistant_id = assistant_msg.pk

        flush_state: Dict[str, Any] = {'t': 0.0, 'c': 0, 'r': 0, 'e': 0}

        def persist_assistant_partial(*, force: bool = False) -> None:
            """节流写库：约每 0.2s 或每增长约 96 字正文 / 推理或工具事件变化时刷新。"""
            now = time.monotonic()
            c = len(agg.get('content') or '')
            r = len(agg.get('reasoning') or '')
            e = len(agg.get('exec_events') or [])
            if not force:
                if (now - flush_state['t'] < 0.2) and (c - flush_state['c'] < 96) and r == flush_state['r'] and e == flush_state['e']:
                    return
            flush_state['t'] = now
            flush_state['c'] = c
            flush_state['r'] = r
            flush_state['e'] = e
            try:
                meta = _assistant_stream_metadata(agg, body_in, stream_error, streaming=True)
                AgentChatMessage.objects.filter(pk=assistant_id).update(
                    content=agg.get('content') or '',
                    metadata=meta,
                )
                AgentChatSession.objects.filter(pk=session.pk).update(updated_at=timezone.now())
            except Exception as ex:
                logger.warning('流式增量落库失败: %s', ex)

        def stream():
            nonlocal text_buf, stream_error
            try:
                for chunk in upstream.iter_content(chunk_size=64):
                    if chunk:
                        yield chunk
                        text_buf += chunk.decode('utf-8', errors='replace')
                        while '\n\n' in text_buf:
                            raw, text_buf = text_buf.split('\n\n', 1)
                            _apply_sse_block(raw, agg)
                            persist_assistant_partial(force=False)
            except Exception as e:
                stream_error = str(e)
                logger.exception('转发 Agent 流异常: %s', e)
            finally:
                try:
                    upstream.close()
                except Exception:
                    pass
                if text_buf.strip():
                    tail = text_buf
                    if '\n\n' in tail:
                        for part in tail.split('\n\n')[:-1]:
                            _apply_sse_block(part, agg)
                        last = tail.split('\n\n')[-1]
                        if last.strip():
                            _apply_sse_block(last, agg)
                    else:
                        _apply_sse_block(tail, agg)
                content = (agg.get('content') or '').strip()
                if not content and stream_error:
                    content = f'请求失败：{stream_error}'
                meta_final = _assistant_stream_metadata(agg, body_in, stream_error, streaming=False)
                try:
                    AgentChatMessage.objects.filter(pk=assistant_id).update(
                        content=content,
                        metadata=meta_final,
                    )
                    AgentChatSession.objects.filter(pk=session.pk).update(updated_at=timezone.now())
                    if AgentChatMessage.objects.filter(session_id=session.pk).count() == 2:
                        _maybe_refine_session_title_after_first_assistant(session.pk, base_url)
                except Exception as e:
                    logger.exception('保存助手消息失败: %s', e)

        return StreamingHttpResponse(
            stream(),
            content_type='text/event-stream',
            headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'},
        )
