"""流水线任务 API 与页面视图。"""
import logging
from django.db.models import Prefetch
from django.http import HttpResponse
from django.template.loader import render_to_string
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from pipeline.models import (
    PipelineTask,
    PipelineStepRun,
    PipelineStepRunChunk,
    PipelineStepRunUtterance,
    PipelineStepRunMetricsParticipant,
    PipelineStepRunEvalParticipant,
    PIPELINE_STEP_TRANSCRIBE,
    PIPELINE_STEP_REFINE,
    PIPELINE_STEP_LABEL,
    PIPELINE_STEP_METRICS,
    PIPELINE_STEP_EVALUATION,
)
from pipeline.runner import start_pipeline_thread
from school.models import Student, StudentVoiceProfile, ClassTeacher
from discussions.models import Discussion

logger = logging.getLogger(__name__)

STEP_RUNS_PREFETCH = [
    Prefetch("chunks", queryset=PipelineStepRunChunk.objects.order_by("chunk_order")),
    Prefetch("utterances", queryset=PipelineStepRunUtterance.objects.order_by("utterance_order")),
    Prefetch(
        "metrics_participants",
        queryset=PipelineStepRunMetricsParticipant.objects.order_by("participant_order"),
    ),
    Prefetch(
        "eval_participants",
        queryset=PipelineStepRunEvalParticipant.objects.order_by("participant_order"),
    ),
    "metrics_summary",
    "metrics_group",
    "eval_group",
]


class PipelineOptionsAPIView(APIView):
    """GET 当前学生所在班级的科目、教师、已有讨论列表，供流水线任务表单下拉选择。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            me = Student.objects.select_related('school_class').get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {'error': '当前账号不是学生或学号不存在。'},
                status=status.HTTP_403_FORBIDDEN,
            )
        sc = me.school_class
        if not sc:
            return Response({
                'subjects': [],
                'teachers': [],
                'discussions': [],
            })

        subjects = list(
            ClassTeacher.objects.filter(school_class=sc)
            .values_list('subject', flat=True)
            .distinct()
            .order_by('subject')
        )
        teachers = list(
            ClassTeacher.objects.filter(school_class=sc)
            .select_related('teacher')
            .order_by('teacher__teacher_id')
        )
        seen_teacher_ids = set()
        teachers_list = []
        for ct in teachers:
            if ct.teacher_id not in seen_teacher_ids and ct.teacher_id:
                seen_teacher_ids.add(ct.teacher_id)
                teachers_list.append({
                    'teacher_id': ct.teacher_id,
                    'teacher_name': ct.teacher.teacher_name if ct.teacher else ct.teacher_id,
                })
        discussions = list(
            Discussion.objects.filter(school_class=sc)
            .order_by('-timestamp')[:100]
            .values('id', 'timestamp', 'subject')
        )
        return Response({
            'subjects': subjects,
            'teachers': teachers_list,
            'discussions': [{'id': d['id'], 'timestamp': d['timestamp'] or '', 'subject': d['subject'] or ''} for d in discussions],
        })


class PipelineGroupMembersAPIView(APIView):
    """GET 当前学生同班同组的成员列表及是否已有声纹，供流水线页勾选参与人。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            me = Student.objects.select_related('school_class').get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {'error': '当前账号不是学生或学号不存在。'},
                status=status.HTTP_403_FORBIDDEN,
            )
        group = Student.objects.filter(
            school_class=me.school_class,
            group_id=me.group_id,
        ).order_by('group_inner_id').values('student_id', 'student_name')
        with_voice = set(
            StudentVoiceProfile.objects.filter(
                student_id__in=[g['student_id'] for g in group]
            ).values_list('student_id', flat=True)
        )
        members = [
            {
                'student_id': g['student_id'],
                'student_name': g['student_name'] or g['student_id'],
                'has_voice': g['student_id'] in with_voice,
            }
            for g in group
        ]
        return Response({'members': members})


def _serialize_pipeline_task(task, request=None):
    """将 PipelineTask 转为 API 响应用字典。request 用于生成绝对音频 URL（可选）。"""
    data = {
        'id': str(task.id),
        'owner': task.owner_id and str(task.owner_id),
        'status': task.status,
        'current_step': task.current_step,
        'audio_filename': task.audio_filename or '',
        'audio_url': None,
        'student_ids': task.student_ids or [],
        'subject': task.subject or '',
        'discussion_timestamp': task.discussion_timestamp or '',
        'teacher_id': task.teacher_id or '',
        'group_id': task.group_id or '',
        'language': task.language or 'zh',
        'error_message': task.error_message or '',
        'created_at': task.created_at.isoformat() if task.created_at else None,
        'updated_at': task.updated_at.isoformat() if task.updated_at else None,
        'discussion_id': str(task.discussion_id) if task.discussion_id else None,
        'reserved_discussion_id': (getattr(task, 'reserved_discussion_id', None) or None) or None,
    }
    if getattr(task, 'school_class_id', None):
        data['school_class_id'] = task.school_class_id
    else:
        data['school_class_id'] = None
    if task.audio:
        url = task.audio.url
        if request and url:
            data['audio_url'] = request.build_absolute_uri(url)
        else:
            data['audio_url'] = url
    return data


def _output_from_normalized_tables(step_run):
    step_order = step_run.step_order
    if step_order in (PIPELINE_STEP_TRANSCRIBE, PIPELINE_STEP_REFINE, PIPELINE_STEP_LABEL):
        uts = list(step_run.utterances.all())
        if not uts:
            return None
        return {
            "utterances": [
                {
                    "start": float(u.start),
                    "end": float(u.end),
                    "speaker": u.speaker,
                    "student_id": u.student_id,
                    "text": u.text,
                    "label": u.label or None,
                    "reason": u.reason or None,
                }
                for u in uts
            ]
        }
    if step_order == PIPELINE_STEP_METRICS:
        try:
            summary = step_run.metrics_summary
        except Exception:
            return None
        participants = list(step_run.metrics_participants.all())
        try:
            group = step_run.metrics_group
        except Exception:
            group = None
        return {
            "summary": {
                "total_utterances": summary.total_utterances,
                "total_participants": summary.total_participants,
            },
            "participants": [
                {
                    "speaker": p.speaker,
                    "student_id": p.student_id,
                    "surface": {
                        "utterance_count": p.utterance_count,
                        "frequency_ratio": float(p.frequency_ratio),
                        "total_duration_sec": float(p.total_duration_sec),
                        "avg_duration_sec": float(p.avg_duration_sec),
                        "total_chars": p.total_chars,
                        "speech_rate_chars_per_sec": float(p.speech_rate_chars_per_sec),
                    },
                    "cognitive": {
                        "labeled_count": p.labeled_count,
                        "BE": float(p.BE),
                        "CDI": float(p.CDI),
                        "IDI": float(p.IDI),
                        "MDI": float(p.MDI),
                        "KCI": float(p.KCI),
                        "CCI": float(p.CCI),
                        "label_counts": p.label_counts or {},
                    },
                    "entropy": {
                        "H_raw": float(p.entropy_raw),
                        "H_normalized": float(p.entropy_normalized),
                    },
                }
                for p in participants
            ],
            "group": {
                "total_utterances": group.total_utterances if group else 0,
                "total_labeled": group.total_labeled if group else 0,
                "label_counts": (group.label_counts or {}) if group else {},
                "entropy_raw": float(group.entropy_raw) if group else 0.0,
                "entropy_normalized": float(group.entropy_normalized) if group else 0.0,
            },
        }
    if step_order == PIPELINE_STEP_EVALUATION:
        try:
            eval_group = step_run.eval_group
        except Exception:
            return None
        participants = list(step_run.eval_participants.all())
        return {
            "group_evaluation": eval_group.group_evaluation,
            "participants_evaluation": [
                {
                    "speaker": p.speaker,
                    "student_id": p.student_id,
                    "evaluation": p.evaluation,
                    "suggestion": p.suggestion,
                }
                for p in participants
            ],
        }
    return None


def _merge_step_run_output(step_run):
    try:
        chunk_list = list(step_run.chunks.all())
    except Exception:
        chunk_list = []
    if not chunk_list:
        return step_run.output
    chunks = [c.payload for c in sorted(chunk_list, key=lambda c: c.chunk_order)]
    if not chunks:
        return step_run.output
    merged = {}
    utterances_acc = []
    for p in chunks:
        if not isinstance(p, dict):
            continue
        if "utterances" in p:
            u = p.get("utterances") or []
            if isinstance(u, list):
                utterances_acc.extend(u)
        else:
            merged = dict(p)
    if utterances_acc:
        merged["utterances"] = utterances_acc
    return merged if merged else step_run.output


def _serialize_step_run(step_run):
    output = _output_from_normalized_tables(step_run)
    if output is None:
        output = _merge_step_run_output(step_run)
    return {
        "step_order": step_run.step_order,
        "status": step_run.status,
        "output": output,
        "error_message": step_run.error_message or "",
        "started_at": step_run.started_at.isoformat() if step_run.started_at else None,
        "finished_at": step_run.finished_at.isoformat() if step_run.finished_at else None,
    }


class PipelineTaskListCreateView(APIView):
    """GET 当前用户流水线任务列表（分页）；POST 创建草稿任务。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        page = max(1, int(request.query_params.get('page', 1)))
        page_size = max(1, min(100, int(request.query_params.get('page_size', 20))))
        qs = PipelineTask.objects.filter(owner=request.user).order_by('-created_at')
        total = qs.count()
        start = (page - 1) * page_size
        tasks = list(qs[start:start + page_size])
        return Response({
            'total': total,
            'page': page,
            'page_size': page_size,
            'results': [_serialize_pipeline_task(t, request=request) for t in tasks],
        })

    def post(self, request):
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
            _serialize_pipeline_task(task, request=request),
            status=status.HTTP_201_CREATED,
        )


class PipelineTaskDetailUpdateView(APIView):
    """GET 单条任务详情（含步骤）；PATCH 更新任务（仅 draft）。"""
    permission_classes = [IsAuthenticated]

    def get(self, request, task_id):
        try:
            task = PipelineTask.objects.get(id=task_id, owner=request.user)
        except PipelineTask.DoesNotExist:
            return Response({'error': '任务不存在或无权查看'}, status=status.HTTP_404_NOT_FOUND)
        data = _serialize_pipeline_task(task, request=request)
        data['step_runs'] = [_serialize_step_run(s) for s in task.step_runs.prefetch_related(*STEP_RUNS_PREFETCH).order_by('step_order')]
        return Response(data)

    def patch(self, request, task_id):
        try:
            task = PipelineTask.objects.get(id=task_id, owner=request.user)
        except PipelineTask.DoesNotExist:
            return Response({'error': '任务不存在或无权操作'}, status=status.HTTP_404_NOT_FOUND)
        if task.status != 'draft':
            return Response({'error': '仅草稿状态可编辑'}, status=status.HTTP_400_BAD_REQUEST)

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
                import json as _j
                try:
                    ids = _j.loads(ids)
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
            if sid is None or sid == '':
                task.school_class_id = None
            else:
                task.school_class_id = sid
            update_fields.append('school_class_id')
        if 'is_streaming' in data:
            task.is_streaming = str(data['is_streaming']).lower() in ('true', '1', 'yes')
            update_fields.append('is_streaming')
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
        data = _serialize_pipeline_task(task, request=request)
        data['step_runs'] = [_serialize_step_run(s) for s in task.step_runs.prefetch_related(*STEP_RUNS_PREFETCH).order_by('step_order')]
        return Response(data)

    def delete(self, request, task_id):
        try:
            task = PipelineTask.objects.get(id=task_id, owner=request.user)
        except PipelineTask.DoesNotExist:
            return Response({'error': '任务不存在或无权操作'}, status=status.HTTP_404_NOT_FOUND)
        task.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PipelineTaskStartView(APIView):
    """POST 开始执行流水线。"""
    permission_classes = [IsAuthenticated]

    def post(self, request, task_id):
        try:
            task = PipelineTask.objects.get(id=task_id, owner=request.user)
        except PipelineTask.DoesNotExist:
            return Response({'error': '任务不存在或无权操作'}, status=status.HTTP_404_NOT_FOUND)
        if task.status not in ('draft', 'pending', 'running', 'failed'):
            return Response({'error': '仅草稿/待执行/执行中/失败时可开始或续跑'}, status=status.HTTP_400_BAD_REQUEST)
        if task.status == 'draft':
            if not task.audio:
                return Response({'error': '请先上传音频文件'}, status=status.HTTP_400_BAD_REQUEST)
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
            raw = (request.data or {}).get('is_streaming')
            if raw is not None:
                task.is_streaming = str(raw).lower() in ('true', '1', 'yes')
                uf.append('is_streaming')
            task.save(update_fields=uf)
        started = start_pipeline_thread(str(task.id))
        task.refresh_from_db()
        return Response(
            {
                'id': str(task.id),
                'status': task.status,
                'message': '流水线已提交，将在后台执行。关浏览器或退出登录不影响执行。',
                'started': started,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class PipelineTaskConfirmDiscussionView(APIView):
    """POST 确认并将流水线结果写入正式讨论表。"""
    permission_classes = [IsAuthenticated]

    def post(self, request, task_id):
        from pipeline.discussion import validate_task_for_discussion, write_pipeline_to_discussion

        step_runs_qs = PipelineStepRun.objects.prefetch_related(*STEP_RUNS_PREFETCH).order_by("step_order")
        try:
            task = PipelineTask.objects.prefetch_related(
                Prefetch("step_runs", queryset=step_runs_qs),
            ).get(id=task_id, owner=request.user)
        except PipelineTask.DoesNotExist:
            return Response({'error': '任务不存在或无权操作'}, status=status.HTTP_404_NOT_FOUND)

        if task.discussion_id:
            return Response(
                {'error': '已写入讨论，无需重复确认', 'discussion_id': str(task.discussion_id)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        errors = validate_task_for_discussion(task)
        if errors:
            return Response({'error': '校验未通过', 'errors': errors}, status=status.HTTP_400_BAD_REQUEST)

        disc, write_err = write_pipeline_to_discussion(task)
        if write_err:
            return Response({'error': '写入讨论失败', 'detail': write_err}, status=status.HTTP_400_BAD_REQUEST)

        task.refresh_from_db()
        data = _serialize_pipeline_task(task, request=request)
        step_runs_list = list(task.step_runs.prefetch_related(*STEP_RUNS_PREFETCH).order_by('step_order'))
        data['step_runs'] = [_serialize_step_run(s) for s in step_runs_list]
        return Response(data, status=status.HTTP_200_OK)


class PipelineListPageView(APIView):
    """GET 流水线任务列表页（HTML）。"""
    permission_classes = [AllowAny]

    def get(self, request):
        html = render_to_string("pipeline_list.html", {})
        return HttpResponse(html, content_type="text/html; charset=utf-8")


class PipelineTaskDetailPageView(APIView):
    """GET 单条流水线任务详情/编辑页（HTML）。"""
    permission_classes = [AllowAny]

    def get(self, request, task_id):
        html = render_to_string("pipeline_task_detail.html", {"task_id": str(task_id)})
        return HttpResponse(html, content_type="text/html; charset=utf-8")
