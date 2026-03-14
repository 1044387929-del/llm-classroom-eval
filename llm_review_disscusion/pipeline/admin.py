from django.contrib import admin
from pipeline.models import (
    PipelineTask,
    PipelineStepRun,
    PipelineStepRunChunk,
    PipelineStepRunUtterance,
    PipelineStepRunMetricsSummary,
    PipelineStepRunMetricsParticipant,
    PipelineStepRunMetricsGroup,
    PipelineStepRunEvalGroup,
    PipelineStepRunEvalParticipant,
)


@admin.register(PipelineTask)
class PipelineTaskAdmin(admin.ModelAdmin):
    list_display = ("id", "owner", "status", "current_step", "subject", "created_at")
    list_filter = ("status",)
    search_fields = ("id", "subject", "owner__username")


@admin.register(PipelineStepRun)
class PipelineStepRunAdmin(admin.ModelAdmin):
    list_display = ("id", "task", "step_order", "status", "started_at", "finished_at")
    list_filter = ("status", "step_order")


admin.site.register(PipelineStepRunChunk)
admin.site.register(PipelineStepRunUtterance)
admin.site.register(PipelineStepRunMetricsSummary)
admin.site.register(PipelineStepRunMetricsParticipant)
admin.site.register(PipelineStepRunMetricsGroup)
admin.site.register(PipelineStepRunEvalGroup)
admin.site.register(PipelineStepRunEvalParticipant)
