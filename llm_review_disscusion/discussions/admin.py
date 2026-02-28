from django.contrib import admin
from discussions.models import Discussion, Participant, Utterance, BrowseHistory


@admin.register(BrowseHistory)
class BrowseHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'username', 'user_type', 'discussion', 'browsed_at')
    list_filter = ('browsed_at',)
    search_fields = ('user__username', 'discussion__id')
    ordering = ('-browsed_at',)
    date_hierarchy = 'browsed_at'


admin.site.register(Discussion)
admin.site.register(Participant)
admin.site.register(Utterance)

# Register your models here.
