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
        fields = ('id', 'title', 'is_archived', 'created_at', 'updated_at')
        read_only_fields = ('id', 'created_at', 'updated_at')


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
