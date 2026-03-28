"""智能对话会话与消息序列化。"""
from rest_framework import serializers

from .models import AgentChatMessage, AgentChatSession


class AgentChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentChatMessage
        fields = ('id', 'role', 'content', 'metadata', 'created_at')
        read_only_fields = fields


class AgentChatSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentChatSession
        fields = ('id', 'title', 'title_user_defined', 'is_archived', 'created_at', 'updated_at')
        read_only_fields = ('id', 'title_user_defined', 'created_at', 'updated_at')


class AgentChatSessionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentChatSession
        fields = ('title',)

    def create(self, validated_data):
        validated_data.setdefault('title', '新对话')
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class AgentChatSessionUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentChatSession
        fields = ('title', 'is_archived')

    def update(self, instance, validated_data):
        if 'title' in validated_data:
            validated_data['title_user_defined'] = True
            t = (validated_data.get('title') or '').strip()
            if not t:
                validated_data['title'] = '新对话'
            else:
                validated_data['title'] = t[:200]
        return super().update(instance, validated_data)
