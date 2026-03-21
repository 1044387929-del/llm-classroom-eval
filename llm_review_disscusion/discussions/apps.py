from django.apps import AppConfig


class DiscussionsConfig(AppConfig):
    name = 'discussions'
    verbose_name = "讨论"
    verbose_name_plural = "讨论"

    def ready(self):
        import discussions.signals  # noqa: F401