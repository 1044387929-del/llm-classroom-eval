from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from django.db.models import Prefetch

from .models import Discussion, Utterance
from school.models import Student, Teacher

# Discussion 表字段（用于序列化）；教师、对话记录通过关联模型带出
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
        # 1. 跨表：通过 Participant 反查该学生参与过的讨论 id（利用 Discussion 与 Participant 的外键）
        discussion_ids = list(
            Discussion.objects
            .filter(participant__student=student.student_id)
            .distinct()
            .values_list('id', flat=True)
        )
        if not discussion_ids:
            return Response({
                "student_id": student.student_id,
                "discussions": [],
            })
        # 2. 用模型关联做跨表：prefetch 带出该讨论下所有发言；教师名用 discussion 的 teacher_id 跨表查 Teacher
        qs = (
            Discussion.objects
            .filter(id__in=discussion_ids)
            .prefetch_related(
                Prefetch('utterance_set', queryset=Utterance.objects.order_by('sequence'))
            )
            .order_by('-timestamp')
        )
        # 用每条讨论的 teacher_id 查 Teacher 模型，得到 teacher_id -> teacher_name 映射
        teacher_ids = [getattr(d, 'teacher_id', None) for d in qs if getattr(d, 'teacher_id', None)]
        teacher_map = {}
        if teacher_ids:
            for t in Teacher.objects.filter(teacher_id__in=teacher_ids).values('teacher_id', 'teacher_name'):
                teacher_map[t['teacher_id']] = t['teacher_name']
        discussions = []
        for d in qs:
            row = {f: getattr(d, f) for f in DISCUSSION_FIELDS}
            row['teacher_name'] = teacher_map.get(getattr(d, 'teacher_id', None))
            # 按 sequence 去重：同一讨论下同一序号只保留一条，避免表中重复数据导致重复返回
            seen_seq = set()
            utterances = []
            for u in d.utterance_set.all():
                if u.sequence not in seen_seq:
                    seen_seq.add(u.sequence)
                    utterances.append({f: getattr(u, f) for f in UTTERANCE_FIELDS})
            row['utterances'] = utterances
            discussions.append(row)
        return Response({
            "student_id": student.student_id,
            "discussions": discussions,
        })