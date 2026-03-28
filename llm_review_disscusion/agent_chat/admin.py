from django.contrib import admin

from .models import AgentChatMessage, AgentChatSession


class AgentChatMessageInline(admin.TabularInline):
    model = AgentChatMessage
    extra = 0
    readonly_fields = ('role', 'content', 'metadata', 'created_at')
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(AgentChatSession)
class AgentChatSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'title_user_defined', 'user', 'is_archived', 'updated_at', 'created_at')
    list_filter = ('is_archived',)
    search_fields = ('title', 'user__username')
    readonly_fields = ('id', 'created_at', 'updated_at')
    inlines = [AgentChatMessageInline]


@admin.register(AgentChatMessage)
class AgentChatMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'session', 'role', 'created_at')
    list_filter = ('role',)
    search_fields = ('content',)
    readonly_fields = ('session', 'role', 'content', 'metadata', 'created_at')
