from django.apps import AppConfig


class SchoolConfig(AppConfig):
    name = 'school'
    verbose_name = "学校"
    verbose_name_plural = "学校"

    def ready(self):
        import school.signals  # noqa: F401