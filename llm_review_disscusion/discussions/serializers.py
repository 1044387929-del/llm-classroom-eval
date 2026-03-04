"""
讨论相关 API 的序列化器，替代 views 中手写 _discussion_to_dict、_participant_to_dict 等冗余逻辑。
"""
from rest_framework import serializers
from django.conf import settings

from discussions.models import Discussion, Utterance, Participant, BrowseHistory
from accounts.models import User


def _get_default_avatar_url(request):
    """返回默认头像 URL，不查库。"""
    default_path = getattr(settings, 'AVATAR_DEFAULT_PATH', 'avatars/dog_head.png')
    url = (getattr(settings, 'MEDIA_URL', '/media/') or '/media/').rstrip('/') + '/' + default_path.lstrip('/')
    return request.build_absolute_uri(url) if request else url


def _get_avatar_url(request, username, avatar_cache=None):
    """
    根据学号/工号返回头像完整 URL，无则返回默认头像。
    若传入 avatar_cache（dict username -> url），则优先查缓存，避免 N+1。
    """
    if avatar_cache is not None and username in avatar_cache:
        return avatar_cache[username]
    if not username:
        return _get_default_avatar_url(request)
    user = User.objects.filter(username=username).first()
    if user and getattr(user, 'avatar', None) and user.avatar:
        return request.build_absolute_uri(user.avatar.url) if request else user.avatar.url
    return _get_default_avatar_url(request)


def build_avatar_cache(request, usernames):
    """
    批量查询 User 头像，返回 {username: url}，用于序列化时避免 N+1。
    usernames: 可迭代，元素为 str 或 None（None 会得到默认头像）。
    """
    usernames = [u for u in usernames if u]
    if not usernames:
        return {}
    default_url = _get_default_avatar_url(request)
    users = User.objects.filter(username__in=usernames).only('username', 'avatar')
    cache = {}
    for u in users:
        url = default_url
        if getattr(u, 'avatar', None) and u.avatar:
            url = request.build_absolute_uri(u.avatar.url) if request else u.avatar.url
        cache[u.username] = url
    # 未查到的用默认
    for u in usernames:
        if u not in cache:
            cache[u] = default_url
    return cache


def build_avatar_cache_for_discussions(request, discussions):
    """从一批 Discussion 实例中收集参与人/教师 username，批量查头像，返回 avatar_cache。"""
    usernames = set()
    for d in discussions:
        tid = getattr(d, 'teacher_id', None)
        if tid:
            usernames.add(tid)
        participant_set = getattr(d, 'participant_set', None)
        if participant_set is not None:
            for p in participant_set.all():
                st = getattr(p, 'student', None)
                if st and getattr(st, 'student_id', None):
                    usernames.add(st.student_id)
    return build_avatar_cache(request, usernames)


class UtteranceSerializer(serializers.ModelSerializer):
    """单条发言，用于嵌套在 Discussion 中。"""
    class Meta:
        model = Utterance
        fields = (
            'sequence', 'speaker_name', 'text', 'tag_code',
            'time_start', 'time_end', 'annotation_reason',
        )


class ParticipantListSerializer(serializers.ModelSerializer):
    """列表用：仅参与者标识与头像，减少单页数据量。"""
    id = serializers.IntegerField(read_only=True)
    student_id = serializers.SerializerMethodField(read_only=True)
    student_name = serializers.SerializerMethodField(read_only=True)
    avatar_url = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Participant
        fields = ('id', 'speaker_name', 'group_inner_id', 'student_id', 'student_name', 'avatar_url')

    def get_student_id(self, obj):
        st = getattr(obj, 'student', None)
        return getattr(st, 'student_id', None) if st else None

    def get_student_name(self, obj):
        st = getattr(obj, 'student', None)
        return getattr(st, 'student_name', None) if st else None

    def get_avatar_url(self, obj):
        request = self.context.get('request')
        if not request or not getattr(obj, 'student', None):
            return None
        cache = self.context.get('avatar_cache')
        return _get_avatar_url(request, obj.student.student_id, avatar_cache=cache)


class ParticipantSerializer(serializers.ModelSerializer):
    """参与者：个人指标与评语，以及关联 Student 的学号、姓名、性别。详情时可带 avatar_url。"""
    id = serializers.IntegerField(read_only=True)
    student_id = serializers.SerializerMethodField(read_only=True)
    student_name = serializers.SerializerMethodField(read_only=True)
    gender = serializers.SerializerMethodField(read_only=True)
    avatar_url = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Participant
        fields = (
            'id', 'speaker_name', 'group_inner_id',
            'Ts', 'CDI', 'IDI', 'MDI', 'KCI', 'CCI', 'BE',
            'total_duration_sec', 'avg_duration_sec', 'total_chars', 'avg_speech_rate', 'speech_frequency_ratio',
            'entropy_H', 'fR', 'fCH', 'fB', 'fCA', 'fIRE', 'fIB', 'fRD', 'fC', 'fE', 'fG',
            'ai_evaluation', 'ai_suggestion', 'teacher_evaluation', 'teacher_suggestion', 'speech_rates',
            'student_id', 'student_name', 'gender', 'avatar_url',
        )

    def get_student_id(self, obj):
        st = getattr(obj, 'student', None)
        return getattr(st, 'student_id', None) if st else None

    def get_student_name(self, obj):
        st = getattr(obj, 'student', None)
        return getattr(st, 'student_name', None) if st else None

    def get_gender(self, obj):
        st = getattr(obj, 'student', None)
        return getattr(st, 'gender', None) if st else None

    def get_avatar_url(self, obj):
        request = self.context.get('request')
        if not request or not obj or not getattr(obj, 'student', None):
            return None
        cache = self.context.get('avatar_cache')
        return _get_avatar_url(request, obj.student.student_id, avatar_cache=cache)


class DiscussionSerializer(serializers.ModelSerializer):
    """讨论场次：含小组指标、评语、班级名、教师名，以及嵌套的 utterances、participants。"""
    school_class_name = serializers.CharField(source='school_class.class_name', read_only=True, default=None)
    teacher_name = serializers.SerializerMethodField(read_only=True)
    teacher_avatar_url = serializers.SerializerMethodField(read_only=True)
    utterances = serializers.SerializerMethodField(read_only=True)
    participants = ParticipantSerializer(many=True, read_only=True, source='participant_set')

    class Meta:
        model = Discussion
        fields = (
            'id', 'timestamp', 'group_id', 'subject',
            'total_utterances', 'participant_count',
            'group_CDI', 'group_IDI', 'group_MDI', 'group_KCI', 'group_CCI', 'group_BE',
            'group_entropy_H', 'group_Ts',
            'group_fR', 'group_fCH', 'group_fB', 'group_fCA',
            'group_fIRE', 'group_fIB', 'group_fRD', 'group_fC', 'group_fE', 'group_fG',
            'ai_group_evaluation', 'teacher_group_evaluation',
            'school_class_id', 'teacher_id', 'school_class_name', 'teacher_name', 'teacher_avatar_url',
            'utterances', 'participants',
        )

    def get_teacher_name(self, obj):
        if getattr(obj, 'teacher', None):
            return obj.teacher.teacher_name
        return None

    def get_teacher_avatar_url(self, obj):
        request = self.context.get('request')
        if not request:
            return None
        tid = getattr(obj, 'teacher_id', None)
        cache = self.context.get('avatar_cache')
        return _get_avatar_url(request, tid, avatar_cache=cache) if tid else _get_default_avatar_url(request)

    def get_utterances(self, obj):
        # 懒加载：详情首次请求不包含 utterances，由前端再请求 /utterances/
        if self.context.get('include_utterances') is False:
            return []
        # 与原逻辑一致：按 sequence 排序，按 sequence 去重（保留首次出现）
        return serialize_discussion_utterances(obj)


def serialize_discussion_utterances(discussion):
    """将某场讨论的 utterance_set 序列化为列表（按 sequence 去重），供详情懒加载接口使用。"""
    qs = getattr(discussion, 'utterance_set', None)
    if qs is None:
        return []
    seen = set()
    out = []
    for u in qs.all():
        if u.sequence not in seen:
            seen.add(u.sequence)
            out.append(UtteranceSerializer(u).data)
    return out


class DiscussionListSerializer(serializers.ModelSerializer):
    """
    列表用：不含 utterances（返回空数组），participants 仅含简要字段，减轻单页数据量与查询。
    列表接口使用本序列化器；详情接口使用 DiscussionSerializer。
    """
    school_class_name = serializers.CharField(source='school_class.class_name', read_only=True, default=None)
    teacher_name = serializers.SerializerMethodField(read_only=True)
    teacher_avatar_url = serializers.SerializerMethodField(read_only=True)
    participants = ParticipantListSerializer(many=True, read_only=True, source='participant_set')

    class Meta:
        model = Discussion
        fields = (
            'id', 'timestamp', 'group_id', 'subject',
            'total_utterances', 'participant_count',
            'group_CDI', 'group_IDI', 'group_MDI', 'group_KCI', 'group_CCI', 'group_BE',
            'group_entropy_H', 'group_Ts',
            'group_fR', 'group_fCH', 'group_fB', 'group_fCA',
            'group_fIRE', 'group_fIB', 'group_fRD', 'group_fC', 'group_fE', 'group_fG',
            'ai_group_evaluation', 'teacher_group_evaluation',
            'school_class_id', 'teacher_id', 'school_class_name', 'teacher_name', 'teacher_avatar_url',
            'participants',
        )

    def get_teacher_name(self, obj):
        if getattr(obj, 'teacher', None):
            return obj.teacher.teacher_name
        return None

    def get_teacher_avatar_url(self, obj):
        request = self.context.get('request')
        if not request:
            return None
        tid = getattr(obj, 'teacher_id', None)
        cache = self.context.get('avatar_cache')
        return _get_avatar_url(request, tid, avatar_cache=cache) if tid else _get_default_avatar_url(request)

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data['utterances'] = []  # 列表不返回发言内容，详情再查
        return data
