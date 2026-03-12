import json as _json_module
import logging
import multiprocessing
import tempfile
import threading
import uuid
from pathlib import Path

import requests
from django.conf import settings
from django.core.files.storage import default_storage
from django.http import HttpResponse
from django.template.loader import render_to_string
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from school.models import Student, StudentVoiceProfile

logger = logging.getLogger(__name__)

# 与 pyannote 一致的音频后缀白名单
VOICE_UPLOAD_ALLOWED_EXT = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".webm"}

# 讨论转录任务：job_id -> { owner, cancelled, status, result, error, process? }
_transcribe_jobs = {}
_transcribe_jobs_lock = threading.Lock()
POLL_INTERVAL = 0.5


def _transcribe_worker(url, data, files, result_path):
    """在子进程中执行：请求 FastAPI 并写入结果到文件。被 terminate 时连接关闭，FastAPI 会收到断开。"""
    try:
        resp = requests.post(url, data=data, files=files, timeout=120)
        if resp.status_code == 200:
            result_path.write_text(_json_module.dumps(resp.json(), ensure_ascii=False), encoding="utf-8")
        else:
            result_path.write_text(
                _json_module.dumps({"error": resp.text or f"HTTP {resp.status_code}"}, ensure_ascii=False),
                encoding="utf-8",
            )
    except Exception as e:
        result_path.write_text(_json_module.dumps({"error": str(e)}, ensure_ascii=False), encoding="utf-8")


def _run_transcribe_job(job_id, url, data, files):
    """在后台线程中启动子进程请求 FastAPI。用户取消时终止子进程，连接关闭后 FastAPI 会中止 GPU 计算。"""
    import time
    with _transcribe_jobs_lock:
        job = _transcribe_jobs.get(job_id)
        if not job or job.get("status") != "running":
            return
    result_path = Path(tempfile.gettempdir()) / f"transcribe_result_{job_id}.json"
    try:
        proc = multiprocessing.Process(target=_transcribe_worker, args=(url, data, files, result_path))
        proc.start()
        with _transcribe_jobs_lock:
            j = _transcribe_jobs.get(job_id)
            if j:
                j["process"] = proc
        while True:
            proc.join(timeout=POLL_INTERVAL)
            if not proc.is_alive():
                break
            with _transcribe_jobs_lock:
                j = _transcribe_jobs.get(job_id)
                if j and j.get("cancelled"):
                    try:
                        proc.terminate()
                        proc.join(timeout=2)
                        if proc.is_alive():
                            proc.kill()
                    except Exception:
                        pass
                    if j.get("status") == "running":
                        j["status"] = "cancelled"
                    logger.info("转录任务 %s 已取消并终止子进程，FastAPI 将收到连接断开", job_id)
                    return
        if not result_path.exists():
            with _transcribe_jobs_lock:
                j = _transcribe_jobs.get(job_id)
                if j and not j.get("cancelled"):
                    j["error"] = "转录未返回结果"
                    j["status"] = "done"
            return
        raw = result_path.read_text(encoding="utf-8")
        result_path.unlink(missing_ok=True)
        try:
            out = _json_module.loads(raw)
        except (ValueError, TypeError):
            out = {"error": "响应格式无效"}
        with _transcribe_jobs_lock:
            j = _transcribe_jobs.get(job_id)
            if not j or j.get("cancelled"):
                return
            if out.get("error"):
                j["error"] = out["error"]
                j["status"] = "done"
            else:
                j["result"] = {"utterances": out.get("utterances", [])}
                j["status"] = "done"
    except Exception as e:
        logger.exception("转录任务 %s 异常: %s", job_id, e)
        with _transcribe_jobs_lock:
            j = _transcribe_jobs.get(job_id)
            if j and not j.get("cancelled"):
                j["error"] = str(e)
                j["status"] = "done"
    finally:
        with _transcribe_jobs_lock:
            j = _transcribe_jobs.get(job_id)
            if j and "process" in j:
                del j["process"]


class LoginAPIView(APIView):
    """GET 返回登录页（前端用 JS 调用 /api/jwt/create/ 获取 token）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("login.html", {"request": request})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class HomeAPIView(APIView):
    """GET 返回首页 HTML，页面内通过 localStorage 的 token 请求 /api/users/me/ 展示用户。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("home.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class LogoutAPIView(APIView):
    """GET 重定向到登录页；前端登出主要靠清除 localStorage 再跳转。"""
    permission_classes = [AllowAny]

    def get(self, request):
        from django.shortcuts import redirect
        return redirect("login")


class MyDiscussionsPageView(APIView):
    """GET 返回「我的讨论」列表页 HTML，页面内用 JWT 请求 /api/discussions/student/mine/ 展示简单列表。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("my_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class DiscussionDetailPageView(APIView):
    """GET 返回某场讨论的详情页 HTML，页面内用 JWT 请求 /api/discussions/student/mine/<id>/ 展示完整内容。"""
    permission_classes = [AllowAny]

    def get(self, request, discussion_id):
        html = render_to_string("discussion_detail.html", {"discussion_id": discussion_id})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class ReferenceDocsPageView(APIView):
    """GET 返回参考文档页（学生用简单界面）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("reference_docs.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class ProfilePageView(APIView):
    """GET 返回当前用户基本信息页，页面内用 JWT 请求 /api/users/me/ 展示。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("profile.html", {"request": request})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class VoiceUploadPageView(APIView):
    """GET 返回声纹上传页，学生可上传 WAV 等音频，调用转录服务提取 embedding 并写入库。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("voice_upload.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TranscribePageView(APIView):
    """GET 返回讨论转录页，学生上传讨论音频并选择小组成员，得到粗糙转录文本。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("transcribe.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherMyDiscussionsPageView(APIView):
    """教师：查看自己相关的讨论，列表页（与学生的 my_discussions 结构一致）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("teacher_my_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherDiscussionDetailPageView(APIView):
    """教师：某场讨论的详情页，复用 discussion_detail 模板，传入 api_segment='teacher'。"""
    permission_classes = [AllowAny]

    def get(self, request, discussion_id):
        html = render_to_string("discussion_detail.html", {
            "discussion_id": discussion_id,
            "api_segment": "teacher",
        })
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherSearchDiscussionsPageView(APIView):
    """教师：按条件搜索讨论（占位页，后端逻辑待实现）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("teacher_search_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherAllDiscussionsPageView(APIView):
    """教师：查看所有其他讨论的基本信息（非自己所教班级的讨论）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("teacher_all_discussions.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TeacherAllDiscussionDetailPageView(APIView):
    """教师：某场讨论详情（只读，讨论须非自己所教班级）。"""
    permission_classes = [AllowAny]

    def get(self, request, discussion_id):
        html = render_to_string("discussion_detail.html", {
            "discussion_id": discussion_id,
            "api_segment": "teacher_all",
        })
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class BrowseHistoryPageView(APIView):
    """GET 返回浏览历史独立页面，页面内用 JWT 请求 /api/discussions/browse-history/ 展示列表。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("browse_history.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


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
        url = user.avatar.url
        if request:
            url = request.build_absolute_uri(url)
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


class TranscribeGroupMembersAPIView(APIView):
    """GET 返回当前学生同班同组的成员列表及是否已有声纹，供讨论转录页勾选。仅学生可用。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            me = Student.objects.select_related('school_class').get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {'error': '当前账号不是学生或学号不存在。'},
                status=status.HTTP_403_FORBIDDEN,
            )
        # 同班同组
        group = Student.objects.filter(
            school_class=me.school_class,
            group_id=me.group_id,
        ).order_by('group_inner_id').values('student_id', 'student_name')
        # 哪些有声纹
        with_voice = set(
            StudentVoiceProfile.objects.filter(
                student_id__in=[g['student_id'] for g in group]
            ).values_list('student_id', flat=True)
        )
        members = [
            {'student_id': g['student_id'], 'student_name': g['student_name'] or g['student_id'], 'has_voice': g['student_id'] in with_voice}
            for g in group
        ]
        return Response({'members': members})


class TranscribeDiscussionAPIView(APIView):
    """POST 上传讨论音频 + 小组成员学号，调用 FastAPI 转录，返回粗糙转录结果。仅学生可用。"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            # 获取当前学生
            me = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {'error': '当前账号不是学生或学号不存在。'},
                status=status.HTTP_403_FORBIDDEN,
            )
        # 获取上传的音频文件
        audio_file = request.FILES.get('audio')
        if not audio_file:
            return Response(
                {'error': '请上传讨论音频（字段名：audio）'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        suf = Path(audio_file.name or "").suffix.lower()
        if suf and suf not in VOICE_UPLOAD_ALLOWED_EXT:
            return Response(
                {'error': f'仅支持以下音频格式：{", ".join(sorted(VOICE_UPLOAD_ALLOWED_EXT))}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        student_ids = request.data.get('student_ids') if hasattr(request, 'data') and request.data else request.POST.get('student_ids')
        if not student_ids:
            return Response(
                {'error': '请选择至少一名小组成员（学号）'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if isinstance(student_ids, str):
            import json
            try:
                student_ids = json.loads(student_ids)
            except json.JSONDecodeError:
                student_ids = [s.strip() for s in student_ids.split(',') if s.strip()]
        if not isinstance(student_ids, list):
            student_ids = [student_ids]
        student_ids = [str(s).strip() for s in student_ids if str(s).strip()]

        # 仅允许同班同组
        allowed = set(
            Student.objects.filter(
                school_class=me.school_class,
                group_id=me.group_id,
                student_id__in=student_ids,
            ).values_list('student_id', flat=True)
        )
        if set(student_ids) != allowed:
            return Response(
                {'error': '只能选择本班本组的成员学号。'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        profiles = list(
            StudentVoiceProfile.objects.filter(
                student_id__in=student_ids,
            ).select_related('student')
        )
        if len(profiles) != len(student_ids):
            missing = set(student_ids) - {p.student_id for p in profiles}
            return Response(
                {'error': f'以下学号暂无声纹，请先上传声纹：{", ".join(sorted(missing))}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        if not base_url:
            return Response(
                {'error': '转录服务未配置（TRANSCRIPTION_SERVICE_URL）'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        url = f"{base_url}/transcriptions"

        try:
            audio_bytes = audio_file.read()
        except Exception as e:
            logger.exception("读取音频失败: %s", e)
            return Response(
                {'error': '读取音频失败'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        files = {'audio': (audio_file.name, audio_bytes, audio_file.content_type or 'application/octet-stream')}
        lang = (request.data.get('language') if hasattr(request, 'data') and request.data else request.POST.get('language')) or 'zh'
        data = [('language', lang)]
        for p in profiles:
            data.append(('student_id', p.student_id))
            data.append(('name', p.student.student_name or p.student_id))
            data.append(('embedding', _json_module.dumps(p.embedding)))

        job_id = str(uuid.uuid4())
        with _transcribe_jobs_lock:
            _transcribe_jobs[job_id] = {
                'owner': request.user.username,
                'cancelled': False,
                'status': 'running',
                'result': None,
                'error': None,
            }
        t = threading.Thread(target=_run_transcribe_job, args=(job_id, url, data, files), daemon=True)
        t.start()
        return Response(
            {'job_id': job_id, 'status': 'running', 'status_url': f'/api/transcribe/status/{job_id}/'},
            status=status.HTTP_202_ACCEPTED,
        )


class TranscribeJobStatusAPIView(APIView):
    """GET 查询转录任务状态与结果；DELETE 取消任务（仅任务创建者可操作）。"""
    permission_classes = [IsAuthenticated]

    def _get_job(self, job_id):
        with _transcribe_jobs_lock:
            return _transcribe_jobs.get(job_id)

    def get(self, request, job_id):
        job = self._get_job(job_id)
        if not job:
            return Response({'error': '任务不存在或已过期'}, status=status.HTTP_404_NOT_FOUND)
        if job.get('owner') != request.user.username:
            return Response({'error': '无权查看该任务'}, status=status.HTTP_403_FORBIDDEN)
        out = {'status': job.get('status', 'running')}
        if job.get('result') is not None:
            out['utterances'] = job['result'].get('utterances', [])
        if job.get('error'):
            out['error'] = job['error']
        return Response(out)

    def delete(self, request, job_id):
        job = self._get_job(job_id)
        if not job:
            return Response(status=status.HTTP_204_NO_CONTENT)
        if job.get('owner') != request.user.username:
            return Response({'error': '无权取消该任务'}, status=status.HTTP_403_FORBIDDEN)
        with _transcribe_jobs_lock:
            job['cancelled'] = True
            proc = job.get('process')
        if proc is not None and proc.is_alive():
            try:
                proc.terminate()
                proc.join(timeout=2)
                if proc.is_alive():
                    proc.kill()
            except Exception:
                pass
            logger.info("转录任务 %s 用户取消，已终止请求子进程", job_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
