"""流水线任务 API 与页面视图。"""
import json
import logging
from django.conf import settings
from django.db.models import Prefetch
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet
from rest_framework.mixins import ListModelMixin, CreateModelMixin, RetrieveModelMixin, UpdateModelMixin, DestroyModelMixin
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from pipeline.models import PipelineTask, PipelineStepRun
from pipeline.runner import start_pipeline_thread, start_metrics_eval_thread, start_deep_live_finish_thread
from pipeline.serializers import (
    PipelineTaskSerializer,
    serialize_task_with_steps,
    STEP_RUNS_PREFETCH,
)
from school.models import Student, StudentVoiceProfile, ClassTeacher
from discussions.models import Discussion
from utils.media_helpers import build_avatar_cache, get_default_avatar_url
from utils.cache_helpers import (
    cache_key_pipeline_options,
    cache_key_pipeline_group_members,
    cache_key_pipeline_tasks_list,
    cache_key_pipeline_live_ws,
    cache_get_json,
    cache_set_json,
    CACHE_PIPELINE_OPTIONS_TTL,
    CACHE_PIPELINE_GROUP_MEMBERS_TTL,
    CACHE_PIPELINE_TASKS_LIST_TTL,
    CACHE_PIPELINE_LIVE_WS_TTL,
)

logger = logging.getLogger(__name__)


def _get_student_or_403(request):
    """获取当前用户对应学生，失败返回 403。返回 (student, None) 或 (None, Response)。"""
    try:
        return (Student.objects.select_related('school_class').get(student_id=request.user.username), None)
    except Student.DoesNotExist:
        return (None, Response({'error': '当前账号不是学生或学号不存在。'}, status=status.HTTP_403_FORBIDDEN))


def _apply_task_patch(task, request):
    """将 PATCH 请求应用到任务（仅 draft 可编辑，由调用方校验）。"""
    data = request.data or {}
    update_fields = []
    if 'audio' in request.FILES:
        task.audio = request.FILES['audio']
        task.audio_filename = request.FILES['audio'].name or ''
        update_fields.extend(['audio', 'audio_filename'])
    if 'audio_filename' in data:
        task.audio_filename = str(data['audio_filename'])[:255]
        update_fields.append('audio_filename')
    if 'student_ids' in data:
        ids = data['student_ids']
        if isinstance(ids, str):
            try:
                ids = json.loads(ids)
            except Exception:
                ids = [s.strip() for s in ids.split(',') if s.strip()]
        if isinstance(ids, list):
            task.student_ids = [str(x).strip() for x in ids if str(x).strip()]
            update_fields.append('student_ids')
    if 'subject' in data:
        task.subject = str(data['subject'])[:100]
        update_fields.append('subject')
    if 'discussion_timestamp' in data:
        task.discussion_timestamp = str(data['discussion_timestamp'])[:20]
        update_fields.append('discussion_timestamp')
    if 'teacher_id' in data:
        task.teacher_id = str(data['teacher_id'])[:20]
        update_fields.append('teacher_id')
    if 'language' in data:
        task.language = str(data['language'])[:10]
        update_fields.append('language')
    if 'school_class_id' in data:
        sid = data['school_class_id']
        task.school_class_id = None if sid in (None, '') else sid
        update_fields.append('school_class_id')
    if 'is_streaming' in data:
        task.is_streaming = str(data['is_streaming']).lower() in ('true', '1', 'yes')
        update_fields.append('is_streaming')
    if 'is_deep_pipeline' in data:
        task.is_deep_pipeline = str(data['is_deep_pipeline']).lower() in ('true', '1', 'yes')
        update_fields.append('is_deep_pipeline')
    if 'discussion_id' in data:
        did = (data.get('discussion_id') or '').strip()
        ts = (str(data.get('discussion_timestamp') or '')[:20]).strip()
        if not did:
            task.discussion_id = None
            task.discussion_timestamp = ''
            update_fields.extend(['discussion_id', 'discussion_timestamp'])
        else:
            try:
                disc = Discussion.objects.get(id=did)
                task.discussion_id = disc.id
                task.discussion_timestamp = disc.timestamp or ''
                if hasattr(task, 'reserved_discussion_id'):
                    task.reserved_discussion_id = ''
                update_fields.extend(['discussion_id', 'discussion_timestamp', 'reserved_discussion_id'])
            except Discussion.DoesNotExist:
                task.discussion_id = None
                task.reserved_discussion_id = did
                task.discussion_timestamp = ts
                update_fields.extend(['discussion_id', 'discussion_timestamp', 'reserved_discussion_id'])
    try:
        me = Student.objects.get(student_id=request.user.username)
        task.group_id = str(me.group_id)
        update_fields.append('group_id')
    except Student.DoesNotExist:
        pass
    if update_fields:
        task.save(update_fields=set(update_fields))


class PipelineOptionsAPIView(APIView):
    """GET 当前学生所在班级的科目、教师、已有讨论列表，供流水线任务表单下拉选择。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me, err = _get_student_or_403(request)
        if err:
            return err
        sc = me.school_class
        if not sc:
            return Response({
                'subjects': [],
                'teachers': [],
                'discussions': [],
            })
        ck = cache_key_pipeline_options(sc.class_id)
        cached = cache_get_json(ck)
        if cached is not None:
            return Response(cached)
        # 获取科目列表
        subjects = list(
            ClassTeacher.objects.filter(school_class=sc)
            .values_list('subject', flat=True)
            .distinct()
            .order_by('subject')
        )
        # 获取教师列表
        teachers = list(
            ClassTeacher.objects.filter(school_class=sc)
            .select_related('teacher')
            .order_by('teacher__teacher_id')
        )
        # 获取教师列表（去重）
        seen_teacher_ids = set()
        teachers_list = []
        # 遍历教师列表，去重
        for ct in teachers:
            if ct.teacher_id not in seen_teacher_ids and ct.teacher_id:
                seen_teacher_ids.add(ct.teacher_id)
                teachers_list.append({
                    'teacher_id': ct.teacher_id,
                    'teacher_name': ct.teacher.teacher_name if ct.teacher else ct.teacher_id,
                })
        # 获取讨论列表
        discussions = list(
            Discussion.objects.filter(school_class=sc)
            .order_by('-timestamp')[:100]
            .values('id', 'timestamp', 'subject')
        )
        payload = {
            'subjects': subjects,
            'teachers': teachers_list,
            'discussions': [{'id': d['id'], 'timestamp': d['timestamp'] or '', 'subject': d['subject'] or ''} for d in discussions],
        }
        cache_set_json(ck, payload, CACHE_PIPELINE_OPTIONS_TTL)
        return Response(payload)


class PipelineGroupMembersAPIView(APIView):
    """GET 当前学生同班同组的成员列表及是否已有声纹，供流水线页勾选参与人。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me, err = _get_student_or_403(request)
        if err:
            return err
        ck = cache_key_pipeline_group_members(me.student_id)
        cached = cache_get_json(ck)
        if cached is not None:
            return Response(cached)
        group = Student.objects.filter(
            school_class=me.school_class,
            group_id=me.group_id,
        ).order_by('group_inner_id').values('student_id', 'student_name')
        with_voice = set(
            StudentVoiceProfile.objects.filter(
                student_id__in=[g['student_id'] for g in group]
            ).values_list('student_id', flat=True)
        )
        student_ids = [g['student_id'] for g in group]
        avatar_cache = build_avatar_cache(request, student_ids) if student_ids else {}
        default_avatar = get_default_avatar_url(request)
        members = [
            {
                'student_id': g['student_id'],
                'student_name': g['student_name'] or g['student_id'],
                'has_voice': g['student_id'] in with_voice,
                'avatar_url': avatar_cache.get(g['student_id']) or default_avatar,
            }
            for g in group
        ]
        payload = {'members': members}
        cache_set_json(ck, payload, CACHE_PIPELINE_GROUP_MEMBERS_TTL)
        return Response(payload)


class PipelineLiveWsConfigAPIView(APIView):
    """GET 返回实时转写 WebSocket 地址及参与人声纹（含 embedding），供前端直连 pyannote 边说话边出字。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me, err = _get_student_or_403(request)
        if err:
            return err
        student_ids = request.query_params.get('student_ids')
        if student_ids:
            try:
                ids = [x.strip() for x in student_ids.split(',') if x.strip()]
            except Exception:
                ids = []
        else:
            ids = list(
                Student.objects.filter(
                    school_class=me.school_class,
                    group_id=me.group_id,
                ).values_list('student_id', flat=True)
            )
        allowed = set(
            Student.objects.filter(
                school_class=me.school_class,
                group_id=me.group_id,
                student_id__in=ids,
            ).values_list('student_id', flat=True)
        )
        ids = [i for i in ids if i in allowed]
        uid = str(request.user.pk)
        ck = cache_key_pipeline_live_ws(uid, tuple(sorted(ids)))
        cached = cache_get_json(ck)
        if cached is not None:
            return Response(cached)
        profiles = list(
            StudentVoiceProfile.objects.filter(student_id__in=ids).select_related('student')
        )
        speakers = [
            {
                'student_id': p.student_id,
                'name': (p.student.student_name or p.student_id) if p.student else p.student_id,
                'embedding': p.embedding if isinstance(p.embedding, list) else (p.embedding or []),
            }
            for p in profiles
        ]
        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        ws_url = base_url.replace('http://', 'ws://').replace('https://', 'wss://') + '/ws/transcriptions/live'
        payload = {'ws_url': ws_url, 'speakers': speakers}
        cache_set_json(ck, payload, CACHE_PIPELINE_LIVE_WS_TTL)
        return Response(payload)


class PipelineLiveRefineLabelAPIView(APIView):
    """
    深度流水线实时精修+标注：POST 接收「当前已累积的整段转写」utterances，返回精修与标注结果。

    请求体：utterances（必填，list）、student_ids（可选，用于 allowed_speakers）。
    后端会先做碎片合并（LLM 或句末标点），再调用精修接口、分配时间戳、可选联网纠错、再标注。
    返回：{ refined: [...], labeled: [...] }，每条含 text、speaker、start、end；labeled 还含 label、reason。

    前端应将返回的 refined/labeled 整体替换展示，不要追加，否则会出现同一段话重复、语义重叠。
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from pipeline.runner import refine_and_label_chunk

        me, err = _get_student_or_403(request)
        if err:
            return err
        student_ids = request.data.get('student_ids')
        if isinstance(student_ids, list):
            ids = [str(x).strip() for x in student_ids if str(x).strip()]
        elif isinstance(student_ids, str):
            ids = [x.strip() for x in student_ids.split(',') if x.strip()]
        else:
            ids = []
        allowed = set(
            Student.objects.filter(
                school_class=me.school_class,
                group_id=me.group_id,
                student_id__in=ids,
            ).values_list('student_id', flat=True)
        )
        ids = [i for i in ids if i in allowed]
        profiles = list(
            StudentVoiceProfile.objects.filter(student_id__in=ids).select_related('student')
        )
        speakers = [
            {
                'student_id': p.student_id,
                'name': (p.student.student_name or p.student_id) if p.student else p.student_id,
            }
            for p in profiles
        ]
        utterances = request.data.get('utterances') or []
        if not isinstance(utterances, list):
            return Response({'error': 'utterances 须为数组'}, status=status.HTTP_400_BAD_REQUEST)
        base_url = (getattr(settings, 'TRANSCRIPTION_SERVICE_URL', None) or '').rstrip('/')
        if not base_url:
            return Response({'error': '未配置转写服务'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            out = refine_and_label_chunk(utterances, speakers, base_url)
        except Exception as e:
            return Response(
                {'error': '精修或标注失败', 'detail': str(e)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(out)


class PipelineTaskViewSet(
    ListModelMixin,
    CreateModelMixin,
    RetrieveModelMixin,
    UpdateModelMixin,
    DestroyModelMixin,
    GenericViewSet,
):
    """流水线任务：list/create/retrieve/partial_update/destroy + start/confirm-discussion/run-metrics-eval。"""
    permission_classes = [IsAuthenticated]
    queryset = PipelineTask.objects.all()

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)

    def list(self, request, *args, **kwargs):
        page = max(1, int(request.query_params.get('page', 1)))
        page_size = max(1, min(100, int(request.query_params.get('page_size', 20))))
        ck = cache_key_pipeline_tasks_list(request.user.pk, request)
        cached = cache_get_json(ck)
        if cached is not None:
            return Response(cached)
        qs = self.get_queryset().order_by('-created_at')
        total = qs.count()
        start = (page - 1) * page_size
        tasks = list(qs[start:start + page_size])
        payload = {
            'total': total,
            'page': page,
            'page_size': page_size,
            'results': PipelineTaskSerializer(tasks, many=True, context={"request": request}).data,
        }
        cache_set_json(ck, payload, CACHE_PIPELINE_TASKS_LIST_TTL)
        return Response(payload)

    def create(self, request, *args, **kwargs):
        task = PipelineTask.objects.create(owner=request.user, status='draft', is_streaming=False)
        try:
            me = Student.objects.get(student_id=request.user.username)
            uf = []
            if me.school_class_id:
                task.school_class_id = me.school_class_id
                uf.append('school_class_id')
            task.group_id = str(me.group_id)
            uf.append('group_id')
            if uf:
                task.save(update_fields=uf)
        except Student.DoesNotExist:
            pass
        return Response(
            PipelineTaskSerializer(task, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        task = self.get_object()
        return Response(serialize_task_with_steps(task, request))

    def partial_update(self, request, *args, **kwargs):
        task = self.get_object()
        if task.status != 'draft':
            return Response({'error': '仅草稿状态可编辑'}, status=status.HTTP_400_BAD_REQUEST)
        _apply_task_patch(task, request)
        return Response(serialize_task_with_steps(task, request))

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'], url_path='start')
    def start(self, request, pk=None):
        task = self.get_object()
        if task.status not in ('draft', 'pending', 'running', 'failed'):
            return Response({'error': '仅草稿/待执行/执行中/失败时可开始或续跑'}, status=status.HTTP_400_BAD_REQUEST)
        if task.status == 'draft':
            if not task.audio:
                return Response(
                    {'error': '请先上传音频文件（深层流水线请在录音页终止后由系统自动上传）'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            student_ids = list(task.student_ids) if task.student_ids else []
            if not student_ids:
                return Response({'error': '请选择至少一名参与人（学号）'}, status=status.HTTP_400_BAD_REQUEST)
            profiles_count = StudentVoiceProfile.objects.filter(student_id__in=student_ids).count()
            if profiles_count != len(student_ids):
                missing = set(student_ids) - set(
                    StudentVoiceProfile.objects.filter(student_id__in=student_ids).values_list('student_id', flat=True)
                )
                return Response(
                    {'error': f'以下学号暂无声纹，请先上传声纹：{", ".join(sorted(missing))}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if task.status == 'draft':
            task.status = 'pending'
            uf = ['status', 'updated_at']
            for field in ('is_streaming', 'is_deep_pipeline'):
                raw = (request.data or {}).get(field)
                if raw is not None:
                    setattr(task, field, str(raw).lower() in ('true', '1', 'yes'))
                    uf.append(field)
            task.save(update_fields=uf)
        labeled = (request.data or {}).get('labeled_utterances')
        if getattr(task, 'is_deep_pipeline', False) and isinstance(labeled, list) and len(labeled) > 0:
            started = start_deep_live_finish_thread(str(task.id), labeled)
            task.refresh_from_db()
            return Response(
                {'id': str(task.id), 'status': task.status, 'message': '已提交实时标注结果，仅执行指标与评价。', 'started': started},
                status=status.HTTP_202_ACCEPTED,
            )
        started = start_pipeline_thread(str(task.id))
        task.refresh_from_db()
        return Response(
            {'id': str(task.id), 'status': task.status, 'message': '流水线已提交，将在后台执行。关浏览器或退出登录不影响执行。', 'started': started},
            status=status.HTTP_202_ACCEPTED,
        )

    @action(detail=True, methods=['post'], url_path='confirm-discussion')
    def confirm_discussion(self, request, pk=None):
        from pipeline.discussion import validate_task_for_discussion, write_pipeline_to_discussion

        task = self.get_object()
        step_runs_qs = PipelineStepRun.objects.prefetch_related(*STEP_RUNS_PREFETCH).order_by("step_order")
        task = PipelineTask.objects.prefetch_related(
            Prefetch("step_runs", queryset=step_runs_qs),
        ).get(pk=task.pk)
        if task.discussion_id:
            return Response(
                {'error': '已写入讨论，无需重复确认', 'discussion_id': str(task.discussion_id)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = getattr(request, 'data', None) or {}
        updated = []
        did = (data.get('discussion_id') or '').strip()
        if did:
            task.reserved_discussion_id = did
            updated.append('reserved_discussion_id')
        ts = (str(data.get('discussion_timestamp') or '')[:20]).strip()
        if ts:
            task.discussion_timestamp = ts
            updated.append('discussion_timestamp')
        subj = (str(data.get('subject') or '')[:100]).strip()
        if subj:
            task.subject = subj
            updated.append('subject')
        if updated:
            task.save(update_fields=list(set(updated)))
        try:
            me = Student.objects.get(student_id=request.user.username)
            uf = []
            if not (task.group_id or '').strip() and me.group_id is not None:
                task.group_id = str(me.group_id)
                uf.append('group_id')
            if not task.school_class_id and me.school_class_id:
                task.school_class_id = me.school_class_id
                uf.append('school_class_id')
            if uf:
                task.save(update_fields=uf)
        except Student.DoesNotExist:
            pass
        errors = validate_task_for_discussion(task)
        if errors:
            logger.warning("confirm-discussion 校验未通过 task_id=%s errors=%s", pk, errors)
            return Response({'error': '校验未通过', 'errors': errors}, status=status.HTTP_400_BAD_REQUEST)
        _, write_err = write_pipeline_to_discussion(task)
        if write_err:
            return Response({'error': '写入讨论失败', 'detail': write_err}, status=status.HTTP_400_BAD_REQUEST)
        task.refresh_from_db()
        return Response(serialize_task_with_steps(task, request), status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='run-metrics-eval')
    def run_metrics_eval(self, request, pk=None):
        task = self.get_object()
        if task.status not in ('completed', 'running'):
            return Response(
                {'error': '仅已完成（深层流水线）或执行中的任务可补跑指标与评价'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        step_runs = {s.step_order: s for s in task.step_runs.all()}
        if not step_runs.get(3) or step_runs[3].status != 'success':
            return Response({'error': '请先完成标注步骤（步骤 3）'}, status=status.HTTP_400_BAD_REQUEST)
        if step_runs.get(4) and step_runs[4].status == 'success':
            return Response({'error': '指标与评价已执行过', 'id': str(task.id), 'status': task.status}, status=status.HTTP_400_BAD_REQUEST)
        try:
            started = start_metrics_eval_thread(str(task.id))
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        task.refresh_from_db()
        return Response({'id': str(task.id), 'status': task.status, 'message': '已提交指标与评价，将在后台执行。', 'started': started}, status=status.HTTP_202_ACCEPTED)


