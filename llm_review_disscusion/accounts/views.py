import json
import logging
from pathlib import Path

import requests
from django.conf import settings
from django.core.files.storage import default_storage
from django.http import StreamingHttpResponse
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from school.models import Student, StudentVoiceProfile, Teacher
from utils.media_helpers import build_media_absolute_url

logger = logging.getLogger(__name__)

# 与 pyannote 一致的音频后缀白名单
VOICE_UPLOAD_ALLOWED_EXT = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".webm"}


class RootAPIView(APIView):
    """GET 根路径：纯后端模式，返回 API 说明。"""
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "message": "LLM 讨论评价系统 API",
            "api": "/api/",
            "docs": "请使用 Vue 前端访问页面",
        })


class AvatarUploadAPIView(APIView):
    """POST 上传头像，需 JWT。文件自动按学号/工号命名并写入数据库。"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        avatar_file = request.FILES.get('avatar')
        if not avatar_file:
            return Response({'error': '请选择要上传的图片'}, status=status.HTTP_400_BAD_REQUEST)
        allowed_types = ('image/jpeg', 'image/png', 'image/gif', 'image/webp')
        if avatar_file.content_type and avatar_file.content_type not in allowed_types:
            return Response({'error': '仅支持 JPG、PNG、GIF、WebP 格式'}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        if user.avatar:
            try:
                default_storage.delete(user.avatar.name)
            except Exception:
                pass
        user.avatar = avatar_file
        user.save()
        url = build_media_absolute_url(request, user.avatar)
        return Response({'avatar_url': url}, status=status.HTTP_200_OK)


class VoiceUploadAPIView(APIView):
    """POST 学生上传一段音频，调用转录服务提取声纹 embedding 并写入数据库。仅学生可用。"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {'error': '当前账号不是学生或学号不存在，无法上传声纹。'},
                status=status.HTTP_403_FORBIDDEN,
            )

        audio_file = request.FILES.get('audio')
        if not audio_file:
            return Response(
                {'error': '请选择要上传的音频文件（字段名：audio）'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        suf = Path(audio_file.name or "").suffix.lower()
        if suf and suf not in VOICE_UPLOAD_ALLOWED_EXT:
            return Response(
                {'error': f'仅支持以下音频格式：{", ".join(sorted(VOICE_UPLOAD_ALLOWED_EXT))}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        if not base_url:
            return Response(
                {'error': '声纹服务未配置（TRANSCRIPTION_SERVICE_URL）'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        url = f"{base_url}/embeddings"

        try:
            audio_bytes = audio_file.read()
            files = {'audio': (audio_file.name, audio_bytes, audio_file.content_type or 'application/octet-stream')}
            data = {'student_id': student.student_id, 'name': student.student_name or student.student_id}
            resp = requests.post(url, data=data, files=files, timeout=30)
        except requests.RequestException as e:
            logger.exception("调用声纹服务失败: %s", e)
            return Response(
                {'error': f'声纹服务请求失败：{str(e)}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if resp.status_code != 200:
            try:
                detail = resp.json().get('detail', resp.text)
            except Exception:
                detail = resp.text or f'HTTP {resp.status_code}'
            return Response(
                {'error': f'声纹服务返回错误：{detail}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            body = resp.json()
            embedding = body.get('embedding')
            if not embedding or not isinstance(embedding, list):
                return Response(
                    {'error': '声纹服务返回的 embedding 格式无效'},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
        except (ValueError, TypeError) as e:
            logger.warning("声纹服务响应非 JSON 或解析失败: %s", e)
            return Response(
                {'error': '声纹服务响应格式无效'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        profile, created = StudentVoiceProfile.objects.get_or_create(
            student=student,
            defaults={'embedding': embedding},
        )
        if not created:
            profile.embedding = embedding
            profile.save(update_fields=['embedding'])
        return Response(
            {'ok': True, 'voice_profile_id': profile.pk, 'created_at': profile.created_at.isoformat()},
            status=status.HTTP_201_CREATED,
        )


def _is_teacher(user):
    """判断当前用户是否为教师。"""
    if not user or not user.is_authenticated:
        return False
    return getattr(user, 'user_type', None) == 'teacher'


class AgentModelsAPIView(APIView):
    """GET 获取教师助手可用模型列表，仅教师可访问。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _is_teacher(request.user):
            return Response({'error': '仅教师可访问'}, status=status.HTTP_403_FORBIDDEN)
        base_url = getattr(settings, 'KAMIU_AGENT_URL', None) or ''
        if not base_url:
            return Response({'models': []}, status=status.HTTP_200_OK)
        try:
            resp = requests.get(f'{base_url}/api/models', timeout=10)
            if resp.status_code == 200:
                return Response(resp.json())
            return Response({'models': []})
        except requests.RequestException as e:
            logger.warning("调用 Agent 模型列表失败: %s", e)
            return Response({'models': []})


class AgentChatStreamAPIView(APIView):
    """POST 流式对话，代理到 Kamiu Agent，仅教师可访问。"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not _is_teacher(request.user):
            return Response({'error': '仅教师可访问'}, status=status.HTTP_403_FORBIDDEN)
        base_url = getattr(settings, 'KAMIU_AGENT_URL', None) or ''
        if not base_url:
            return Response(
                {'error': '教师助手服务未配置（KAMIU_AGENT_URL）'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        url = f'{base_url}/api/chat/stream'
        try:
            body = request.body
            resp = requests.post(url, data=body, headers={'Content-Type': 'application/json'}, stream=True, timeout=120)
            if resp.status_code != 200:
                return Response(
                    {'error': resp.text or f'HTTP {resp.status_code}'},
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            def stream():
                # 小块转发，避免 urllib3/requests 大 chunk 与中间层缓冲导致前端长时间看不到首包（SSE 需低延迟）。
                for chunk in resp.iter_content(chunk_size=64):
                    if chunk:
                        yield chunk

            return StreamingHttpResponse(
                stream(),
                content_type='text/event-stream',
                headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'},
            )
        except requests.RequestException as e:
            logger.exception("调用 Agent 流式对话失败: %s", e)
            return Response(
                {'error': f'教师助手请求失败：{str(e)}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )


# 流水线相关视图已迁移至 pipeline app
