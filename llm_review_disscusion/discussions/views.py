from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from django.db.models import Prefetch

from .models import Discussion, Utterance, Participant
from school.models import Student, Teacher

# Discussion 表字段（用于序列化）；教师、对话记录、参与者通过关联模型带出
DISCUSSION_FIELDS = [
    'id', 'timestamp', 'group_id', 'subject',
    'total_utterances', 'participant_count',
    'group_CDI', 'group_IDI', 'group_MDI', 'group_KCI', 'group_CCI', 'group_BE',
    'group_entropy_H', 'group_Ts',
    'group_fR', 'group_fCH', 'group_fB', 'group_fCA',
    'group_fIRE', 'group_fIB', 'group_fRD', 'group_fC', 'group_fE', 'group_fG',
    'ai_group_evaluation', 'teacher_group_evaluation',
    'school_class_id', 'teacher_id',
]
# Utterance 返回字段：发言人、次序、内容、标签
UTTERANCE_FIELDS = ('sequence', 'speaker_name', 'text', 'tag_code', 'time_start', 'time_end', 'annotation_reason')

# Participant 返回字段：个人指标与评语；学号/姓名/性别来自关联 Student
PARTICIPANT_FIELDS = (
    'speaker_name', 'group_inner_id',
    'Ts', 'CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE',
    'total_duration_sec', 'avg_duration_sec', 'total_chars', 'avg_speech_rate', 'speech_frequency_ratio',
    'entropy_H', 'fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG',
    'ai_evaluation', 'ai_suggestion', 'teacher_evaluation', 'teacher_suggestion', 'speech_rates',
)


class MyDiscussionsAPIView(APIView):
    """学生登录后，先查参与的讨论 id，再用 id 在 Discussion 模型里查完整信息返回。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # student = getattr(request.user, 'student_profile', None)
        # if not student:
        #     return Response(
        #         {"detail": "当前账号不是学生，无法查询讨论列表。"},
        #         status=status.HTTP_403_FORBIDDEN,
        #     )
        # # 用登录时的用户名（学号）查学生，保证返回的学号与登录一致
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {"detail": "当前账号不是学生或学号不存在，无法查询讨论列表。"},
                status=status.HTTP_403_FORBIDDEN,
            )
        # 1. 跨表：通过 Participant 反查该学生参与过的讨论 id（Participant.student 按学号关联）
        discussion_ids = list(
            Discussion.objects
            .filter(participant__student__student_id=student.student_id)
            .distinct()
            .values_list('id', flat=True)
        )
        if not discussion_ids:
            return Response({
                "student_id": student.student_id,
                "discussions": [],
            })
        # 2. 跨表：prefetch 发言 + Participant（带 Student），教师名用 teacher_id 查 Teacher
        qs = (
            Discussion.objects
            .filter(id__in=discussion_ids)
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
            )
            .order_by('-timestamp')
        )
        # 用每条讨论的 teacher_id 查 Teacher 模型，得到 teacher_id -> teacher_name 映射
        teacher_ids = [getattr(d, 'teacher_id', None) for d in qs if getattr(d, 'teacher_id', None)]
        teacher_map = {}
        if teacher_ids:
            for t in Teacher.objects.filter(teacher_id__in=teacher_ids).values('teacher_id', 'teacher_name'):
                teacher_map[t['teacher_id']] = t['teacher_name']
        discussions = [_discussion_to_dict(d, teacher_map) for d in qs]
        return Response({
            "student_id": student.student_id,
            "discussions": discussions,
        })


def _participant_to_dict(p):
    """将 Participant 转为字典：个人表现指标 + 关联 Student 的学号、姓名、性别。"""
    out = {f: getattr(p, f) for f in PARTICIPANT_FIELDS}
    if getattr(p, 'student', None):
        st = p.student
        out['student_id'] = getattr(st, 'student_id', None)
        out['student_name'] = getattr(st, 'student_name', None)
        out['gender'] = getattr(st, 'gender', None)
    else:
        out['student_id'] = None
        out['student_name'] = None
        out['gender'] = None
    return out


def _discussion_to_dict(d, teacher_map):
    """将一条 Discussion 转为 API 返回的字典（含 utterances、teacher_name、participants 个人表现）。"""
    row = {f: getattr(d, f) for f in DISCUSSION_FIELDS}
    row['teacher_name'] = teacher_map.get(getattr(d, 'teacher_id', None))
    seen_seq = set()
    utterances = []
    for u in d.utterance_set.all():
        if u.sequence not in seen_seq:
            seen_seq.add(u.sequence)
            utterances.append({f: getattr(u, f) for f in UTTERANCE_FIELDS})
    row['utterances'] = utterances
    # 跨表 Participant：该场讨论下所有参与者的个人表现数据（指标 + 评语 + 学号/姓名/性别）
    row['participants'] = [_participant_to_dict(p) for p in d.participant_set.all()]
    return row


class MyDiscussionDetailAPIView(APIView):
    """GET 返回当前学生参与的某一场讨论的完整详情（同列表单条结构）。"""
    permission_classes = [IsAuthenticated]

    def get(self, request, discussion_id):
        try:
            student = Student.objects.get(student_id=request.user.username)
        except Student.DoesNotExist:
            return Response(
                {"detail": "当前账号不是学生或学号不存在。"},
                status=status.HTTP_403_FORBIDDEN,
            )
        # 仅允许查看自己参与过的讨论（Participant.student 按学号关联）
        participated = Discussion.objects.filter(
            id=discussion_id,
            participant__student__student_id=student.student_id
        ).exists()
        if not participated:
            return Response({"detail": "未参与该讨论或讨论不存在。"}, status=status.HTTP_404_NOT_FOUND)
        qs = (
            Discussion.objects
            .filter(id=discussion_id)
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence')),
                Prefetch('participant_set', queryset=Participant.objects.select_related('student').order_by('group_inner_id'))
            )
        )
        d = qs.first()
        if not d:
            return Response({"detail": "讨论不存在。"}, status=status.HTTP_404_NOT_FOUND)
        teacher_ids = [getattr(d, 'teacher_id', None)] if getattr(d, 'teacher_id', None) else []
        teacher_map = {}
        if teacher_ids:
            for t in Teacher.objects.filter(teacher_id__in=teacher_ids).values('teacher_id', 'teacher_name'):
                teacher_map[t['teacher_id']] = t['teacher_name']
        return Response({
            "student_id": student.student_id,
            "discussion": _discussion_to_dict(d, teacher_map),
        })