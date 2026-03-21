from django.apps import AppConfig


class PipelineConfig(AppConfig):
    name = 'pipeline'
    verbose_name = '流水线'
    verbose_name_plural = '流水线'

    def ready(self):
        import pipeline.signals  # noqa: F401
