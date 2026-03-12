import json as _json_module
import logging
import multiprocessing
import tempfile
import threading
import uuid
from pathlib import Path

import requests
from django.conf import settings
from django.db.models import Max
from django.core.files.storage import default_storage
from django.http import HttpResponse
from django.template.loader import render_to_string
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from accounts.models import User, TranscriptionJob, TranscriptionUtterance
from school.models import Student, StudentVoiceProfile

logger = logging.getLogger(__name__)

# 与 pyannote 一致的音频后缀白名单
VOICE_UPLOAD_ALLOWED_EXT = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".webm"}

# 讨论转录任务：job_id -> { owner, cancelled, status, result, error, process? }（进行中的任务；完成后可从 DB 查）
_transcribe_jobs = {}
_transcribe_jobs_lock = threading.Lock()
# 精修进行中：job_id_str -> [ {"layer": int, "node_index": int}, ... ]，供详情页展示「某节点精修中」
_refine_in_progress = {}
_refine_in_progress_lock = threading.Lock()
POLL_INTERVAL = 0.5


def _job_result_for_response(job):
    """从 TranscriptionUtterance 组装 result（粗糙=layer=0, node_index=1）。"""
    if not job or not hasattr(job, 'utterances'):
        return None
    qs = job.utterances.filter(layer=0, node_index=1).order_by('order')
    utterances = [
        {'speaker': u.speaker, 'student_id': u.student_id, 'start': u.start, 'end': u.end, 'text': u.text}
        for u in qs
    ]
    return {'utterances': utterances} if utterances else None


def _build_version_nodes(job):
    """从 TranscriptionUtterance 按 (layer, node_index) 组装版本树节点列表。"""
    if not job or not hasattr(job, 'utterances'):
        return []
    # 所有有数据的 (layer, node_index)，按 layer、node_index 排序
    rows = (
        job.utterances.values('layer', 'node_index')
        .distinct()
        .order_by('layer', 'node_index')
    )
    nodes = []
    for r in rows:
        layer = r['layer']
        node_index = r['node_index']
        label = '0-1 粗糙' if (layer == 0 and node_index == 1) else f'{layer}-{node_index}'
        qs = job.utterances.filter(layer=layer, node_index=node_index).order_by('order')
        utterances = [
            {'speaker': u.speaker, 'student_id': u.student_id, 'start': u.start, 'end': u.end, 'text': u.text}
            for u in qs
        ]
        nodes.append({
            'layer': layer,
            'node_index': node_index,
            'label': label,
            'utterances': utterances,
        })
    return nodes


def _persist_job_status(job_id, status, result=None, error=None):
    """将任务状态写入数据库；若有 result.utterances 则写入 TranscriptionUtterance（无 result 列）。"""
    try:
        updates = {'status': status}
        if error is not None:
            updates['error'] = error
        TranscriptionJob.objects.filter(id=job_id).update(**updates)
        utterances_list = result.get('utterances') if result and isinstance(result, dict) else None
        if utterances_list:
            try:
                job = TranscriptionJob.objects.get(id=job_id)
                TranscriptionUtterance.objects.filter(job=job, layer=0, node_index=1).delete()
                for i, u in enumerate(utterances_list):
                    if not isinstance(u, dict):
                        continue
                    TranscriptionUtterance.objects.create(
                        job=job,
                        layer=0,
                        node_index=1,
                        order=i + 1,
                        speaker=str(u.get('speaker', ''))[:128],
                        student_id=str(u.get('student_id', ''))[:64],
                        start=float(u.get('start', 0) or 0),
                        end=float(u.get('end', 0) or 0),
                        text=u.get('text') or '',
                    )
            except Exception as e2:
                logger.exception("持久化 TranscriptionUtterance 失败 %s: %s", job_id, e2)
    except Exception as e:
        logger.exception("持久化转录任务状态失败 %s: %s", job_id, e)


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
                    _persist_job_status(job_id, 'cancelled')
                    logger.info("转录任务 %s 已取消并终止子进程，FastAPI 将收到连接断开", job_id)
                    return
        if not result_path.exists():
            with _transcribe_jobs_lock:
                j = _transcribe_jobs.get(job_id)
                if j and not j.get("cancelled"):
                    j["error"] = "转录未返回结果"
                    j["status"] = "done"
                    _persist_job_status(job_id, 'done', error=j.get("error"))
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
                _persist_job_status(job_id, 'done', error=j["error"])
            else:
                j["result"] = {"utterances": out.get("utterances", [])}
                j["status"] = "done"
                _persist_job_status(job_id, 'done', result=j["result"])
    except Exception as e:
        logger.exception("转录任务 %s 异常: %s", job_id, e)
        with _transcribe_jobs_lock:
            j = _transcribe_jobs.get(job_id)
            if j and not j.get("cancelled"):
                j["error"] = str(e)
                j["status"] = "done"
                _persist_job_status(job_id, 'done', error=str(e))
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


class TranscribeJobsPageView(APIView):
    """GET 返回转录任务列表页（从 header「转录任务」进入）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("transcribe_jobs.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class TranscribeJobDetailPageView(APIView):
    """GET 返回单个转录任务详情页（单独打开查看结果与精修）。"""
    permission_classes = [AllowAny]

    def get(self, request, job_id):
        html = render_to_string("transcribe_job_detail.html", {"job_id": str(job_id)})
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
        # 学号 -> 头像 URL（用于转录结果展示发言人头像）
        student_ids = [g['student_id'] for g in group]
        avatar_map = {}
        for u in User.objects.filter(username__in=student_ids):
            if getattr(u, 'avatar', None) and u.avatar:
                try:
                    avatar_map[u.username] = request.build_absolute_uri(u.avatar.url)
                except Exception:
                    pass
        members = [
            {
                'student_id': g['student_id'],
                'student_name': g['student_name'] or g['student_id'],
                'has_voice': g['student_id'] in with_voice,
                'avatar_url': avatar_map.get(g['student_id']) or None,
            }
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

        job_id = uuid.uuid4()
        job_id_str = str(job_id)
        TranscriptionJob.objects.create(
            id=job_id,
            owner=request.user,
            status='running',
            audio_filename=audio_file.name or '',
            student_ids=student_ids,
        )
        with _transcribe_jobs_lock:
            _transcribe_jobs[job_id_str] = {
                'owner': request.user.username,
                'cancelled': False,
                'status': 'running',
                'result': None,
                'error': None,
            }
        t = threading.Thread(target=_run_transcribe_job, args=(job_id_str, url, data, files), daemon=True)
        t.start()
        return Response(
            {'job_id': job_id_str, 'status': 'running', 'status_url': f'/api/transcribe/status/{job_id_str}/'},
            status=status.HTTP_202_ACCEPTED,
        )


class TranscribeJobStatusAPIView(APIView):
    """GET 查询转录任务状态与结果（内存优先，否则查库）；DELETE 取消任务（仅任务创建者可操作）。"""
    permission_classes = [IsAuthenticated]

    def _get_job(self, job_id):
        with _transcribe_jobs_lock:
            mem = _transcribe_jobs.get(job_id)
        if mem is not None:
            return mem
        try:
            job = TranscriptionJob.objects.get(id=job_id)
        except TranscriptionJob.DoesNotExist:
            return None
        return {
            'owner': job.owner.username,
            'status': job.status,
            'result': _job_result_for_response(job),
            'error': job.error or '',
            'cancelled': job.status == 'cancelled',
        }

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
            if job_id in _transcribe_jobs:
                _transcribe_jobs[job_id]['cancelled'] = True
            proc = _transcribe_jobs.get(job_id, {}).get('process') if job_id in _transcribe_jobs else None
        TranscriptionJob.objects.filter(id=job_id).update(status='cancelled')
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


class TranscriptionJobListView(APIView):
    """GET /api/transcribe/jobs/ 当前用户的转录任务列表（分页，不含 result 大字段）。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        page = max(1, int(request.query_params.get('page', 1)))
        page_size = max(1, min(100, int(request.query_params.get('page_size', 20))))
        qs = TranscriptionJob.objects.filter(owner=request.user).order_by('-created_at')
        total = qs.count()
        start = (page - 1) * page_size
        jobs = list(qs.values('id', 'status', 'audio_filename', 'student_ids', 'created_at', 'updated_at')[start:start + page_size])
        for j in jobs:
            j['id'] = str(j['id'])
            if j.get('created_at'):
                j['created_at'] = j['created_at'].isoformat()
            if j.get('updated_at'):
                j['updated_at'] = j['updated_at'].isoformat()
        return Response({
            'total': total,
            'page': page,
            'page_size': page_size,
            'results': jobs,
        })


class TranscriptionJobDetailView(APIView):
    """GET /api/transcribe/jobs/<job_id>/ 当前用户某条转录任务详情（含 result、error）。"""
    permission_classes = [IsAuthenticated]

    def get(self, request, job_id):
        try:
            job = TranscriptionJob.objects.get(id=job_id, owner=request.user)
        except TranscriptionJob.DoesNotExist:
            return Response({'error': '任务不存在或无权查看'}, status=status.HTTP_404_NOT_FOUND)
        job_id_str = str(job.id)
        with _refine_in_progress_lock:
            refine_in_progress = list(_refine_in_progress.get(job_id_str, []))
        return Response({
            'id': job_id_str,
            'status': job.status,
            'audio_filename': job.audio_filename or '',
            'student_ids': job.student_ids or [],
            'result': _job_result_for_response(job),
            'version_nodes': _build_version_nodes(job),
            'refine_in_progress': refine_in_progress,
            'error': job.error or '',
            'created_at': job.created_at.isoformat() if job.created_at else None,
            'updated_at': job.updated_at.isoformat() if job.updated_at else None,
        })


class RefineTranscriptionAPIView(APIView):
    """POST 将粗糙转录结果发给 FastAPI /refinements 做精修（推断说话人、合并碎片、纠错标点），返回精修后的 utterances。"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        if not base_url:
            return Response(
                {'error': '转录服务未配置（TRANSCRIPTION_SERVICE_URL）'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        utterances = request.data.get('utterances') if request.data else None
        if not isinstance(utterances, list):
            return Response(
                {'error': '请提供 utterances 数组'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        body = {
            'utterances': utterances,
            'infer_speakers': request.data.get('infer_speakers', True),
            'merge': request.data.get('merge', True),
            'correct_text': request.data.get('correct_text', True),
            'context_size': max(1, min(10, int(request.data.get('context_size') or 3))),
        }
        if request.data.get('allowed_speakers') is not None:
            body['allowed_speakers'] = request.data['allowed_speakers']
        url = f"{base_url}/refinements"
        try:
            resp = requests.post(url, json=body, timeout=120)
        except requests.RequestException as e:
            logger.exception("调用精修服务失败: %s", e)
            return Response(
                {'error': f'精修服务请求失败：{str(e)}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        if resp.status_code != 200:
            try:
                detail = resp.json().get('detail', resp.text)
            except Exception:
                detail = resp.text or f'HTTP {resp.status_code}'
            return Response(
                {'error': f'精修服务返回错误：{detail}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        try:
            data = resp.json()
            return Response(data)
        except (ValueError, TypeError):
            return Response(
                {'error': '精修服务响应格式无效'},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class SaveJobRefinedAPIView(APIView):
    """POST /api/transcribe/jobs/<job_id>/refined/ 保存精修结果为该任务下的新版本节点。"""
    permission_classes = [IsAuthenticated]

    def post(self, request, job_id):
        try:
            job = TranscriptionJob.objects.get(id=job_id, owner=request.user)
        except TranscriptionJob.DoesNotExist:
            return Response({'error': '任务不存在或无权操作'}, status=status.HTTP_404_NOT_FOUND)
        parent_layer = request.data.get('parent_layer')
        parent_node_index = request.data.get('parent_node_index')
        utterances = request.data.get('utterances')
        if parent_layer is None or parent_node_index is None:
            return Response(
                {'error': '请提供 parent_layer 与 parent_node_index'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(utterances, list):
            return Response(
                {'error': '请提供 utterances 数组'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        parent_layer = int(parent_layer)
        parent_node_index = int(parent_node_index)
        new_layer = parent_layer + 1
        next_node_index = (
            job.utterances.filter(layer=new_layer).aggregate(
                mx=Max('node_index')
            )['mx'] or 0
        ) + 1
        created = []
        for i, u in enumerate(utterances):
            if not isinstance(u, dict):
                continue
            TranscriptionUtterance.objects.create(
                job=job,
                layer=new_layer,
                node_index=next_node_index,
                order=i + 1,
                speaker=str(u.get('speaker', ''))[:128],
                student_id=str(u.get('student_id', ''))[:64],
                start=float(u.get('start', 0) or 0),
                end=float(u.get('end', 0) or 0),
                text=u.get('text') or '',
            )
            created.append(u)
        return Response({
            'layer': new_layer,
            'node_index': next_node_index,
            'label': f'{new_layer}-{next_node_index}',
            'utterances': created,
        }, status=status.HTTP_201_CREATED)


def _run_refine_and_save(job_id_str, parent_layer, parent_node_index, context_size=3, next_node_index=None):
    """后台线程：从 DB 取父节点 → 调精修服务 → 写入新节点。结束时从 _refine_in_progress 移除，便于详情页展示精修中。"""
    new_layer = parent_layer + 1
    try:
        job = TranscriptionJob.objects.get(id=job_id_str)
    except TranscriptionJob.DoesNotExist:
        logger.warning("精修后台任务：任务不存在 job_id=%s", job_id_str)
        return
    if next_node_index is None:
        next_node_index = (
            job.utterances.filter(layer=new_layer).aggregate(mx=Max('node_index'))['mx'] or 0
        ) + 1
    try:
        parent_utterances = list(
            job.utterances.filter(layer=parent_layer, node_index=parent_node_index)
            .order_by('order')
            .values('speaker', 'student_id', 'start', 'end', 'text')
        )
        if not parent_utterances:
            logger.warning("精修后台任务：父节点无数据 job_id=%s layer=%s node=%s", job_id_str, parent_layer, parent_node_index)
            return
        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        if not base_url:
            logger.error("精修后台任务：未配置 TRANSCRIPTION_SERVICE_URL")
            return
        body = {
            'utterances': [
                {'speaker': u['speaker'], 'student_id': u['student_id'], 'start': u['start'], 'end': u['end'], 'text': u['text']}
                for u in parent_utterances
            ],
            'infer_speakers': True,
            'merge': True,
            'correct_text': True,
            'context_size': max(1, min(10, int(context_size))),
        }
        url = f"{base_url}/refinements"
        resp = requests.post(url, json=body, timeout=120)
        if resp.status_code != 200:
            logger.warning("精修后台任务：精修服务返回 %s job_id=%s", resp.status_code, job_id_str)
            return
        try:
            data = resp.json()
            utterances = data.get('utterances') if isinstance(data, dict) else None
        except (ValueError, TypeError):
            logger.warning("精修后台任务：响应格式无效 job_id=%s", job_id_str)
            return
        if not isinstance(utterances, list):
            return
        job = TranscriptionJob.objects.get(id=job_id_str)
        for i, u in enumerate(utterances):
            if not isinstance(u, dict):
                continue
            TranscriptionUtterance.objects.create(
                job=job,
                layer=new_layer,
                node_index=next_node_index,
                order=i + 1,
                speaker=str(u.get('speaker', ''))[:128],
                student_id=str(u.get('student_id', ''))[:64],
                start=float(u.get('start', 0) or 0),
                end=float(u.get('end', 0) or 0),
                text=u.get('text') or '',
            )
        logger.info("精修后台任务完成 job_id=%s 新节点 %s-%s", job_id_str, new_layer, next_node_index)
    finally:
        with _refine_in_progress_lock:
            lst = _refine_in_progress.get(job_id_str, [])
            lst = [x for x in lst if not (x.get('layer') == new_layer and x.get('node_index') == next_node_index)]
            if lst:
                _refine_in_progress[job_id_str] = lst
            else:
                _refine_in_progress.pop(job_id_str, None)


class RefineAndSaveJobAPIView(APIView):
    """POST /api/transcribe/jobs/<job_id>/refine-and-save/ 异步：提交后立即返回 202，精修在后台线程执行，关掉浏览器也会完成。"""
    permission_classes = [IsAuthenticated]

    def post(self, request, job_id):
        try:
            job = TranscriptionJob.objects.get(id=job_id, owner=request.user)
        except TranscriptionJob.DoesNotExist:
            return Response({'error': '任务不存在或无权操作'}, status=status.HTTP_404_NOT_FOUND)
        parent_layer = request.data.get('parent_layer')
        parent_node_index = request.data.get('parent_node_index')
        if parent_layer is None or parent_node_index is None:
            return Response(
                {'error': '请提供 parent_layer 与 parent_node_index'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        parent_layer = int(parent_layer)
        parent_node_index = int(parent_node_index)
        parent_utterances = list(
            job.utterances.filter(layer=parent_layer, node_index=parent_node_index)
            .order_by('order')
            .values('speaker', 'student_id', 'start', 'end', 'text')
        )
        if not parent_utterances:
            return Response(
                {'error': '父节点无发言数据，无法精修'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        if not base_url:
            return Response(
                {'error': '转录/精修服务未配置（TRANSCRIPTION_SERVICE_URL）'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        job_id_str = str(job_id)
        context_size = max(1, min(10, int(request.data.get('context_size') or 3)))
        new_layer = parent_layer + 1
        next_node_index = (
            job.utterances.filter(layer=new_layer).aggregate(mx=Max('node_index'))['mx'] or 0
        ) + 1
        with _refine_in_progress_lock:
            _refine_in_progress.setdefault(job_id_str, []).append({
                'layer': new_layer,
                'node_index': next_node_index,
            })
        t = threading.Thread(
            target=_run_refine_and_save,
            args=(job_id_str, parent_layer, parent_node_index),
            kwargs={'context_size': context_size, 'next_node_index': next_node_index},
            daemon=True,
        )
        t.start()
        return Response(
            {
                'status': 'accepted',
                'message': '精修任务已提交，正在后台执行。',
                'job_id': job_id_str,
                'pending_node': {
                    'layer': new_layer,
                    'node_index': next_node_index,
                    'label': f'{new_layer}-{next_node_index}',
                },
            },
            status=status.HTTP_202_ACCEPTED,
        )
