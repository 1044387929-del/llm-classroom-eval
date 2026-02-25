from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from discussions.models import Discussion
from school.models import Student, Teacher

# 用讨论 id 在 Discussion 表里查时返回的字段（教师姓名用 teacher_id 再查 Teacher 得到）
DISCUSSION_FIELDS = [
    'timestamp', 'group_id', 'subject',
    'total_utterances', 'participant_count',
    'group_CDI', 'group_IDI', 'group_MDI', 'group_KCI', 'group_CCI', 'group_BE',
    'group_entropy_H', 'group_Ts',
    'group_fR', 'group_fCH', 'group_fB', 'group_fCA',
    'group_fIRE', 'group_fIB', 'group_fRD', 'group_fC', 'group_fE', 'group_fG',
    'ai_group_evaluation', 'teacher_group_evaluation',
    'school_class_id', 'teacher_id',
]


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
        # 1. 跨表查出该学生参与过的讨论 id
        try:
            discussion_ids = list(
            Discussion.objects
                .filter(participant__student=student.student_id)
                .distinct()
                .values_list('id', flat=True)
            )
        except Discussion.DoesNotExist:
            return Response(
                {"detail": "讨论不存在。"},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not discussion_ids:
            return Response({
                "student_id": student.student_id,
                "discussions": [],
            })
        # 2. 用 id 在 Discussion 表里查；再用 discussion 里的 teacher_id 查 Teacher 得到教师姓名
        try:
            discussions = list(
                Discussion.objects
                .filter(id__in=discussion_ids)
                .order_by('-timestamp')
                .values(*DISCUSSION_FIELDS)
            )
            teacher_ids = [d['teacher_id'] for d in discussions if d.get('teacher_id')]
            teacher_map = {}
            if teacher_ids:
                for t in Teacher.objects.filter(teacher_id__in=teacher_ids).values('teacher_id', 'teacher_name'):
                    teacher_map[t['teacher_id']] = t['teacher_name']
            for d in discussions:
                d['teacher_name'] = teacher_map.get(d.get('teacher_id'))
            return Response({
                "student_id": student.student_id,
                "discussions": discussions,
            })
        except Discussion.DoesNotExist:
            return Response(
                {"detail": "讨论不存在。"},
                status=status.HTTP_404_NOT_FOUND,
            )