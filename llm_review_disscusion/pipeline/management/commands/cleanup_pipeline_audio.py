"""
删除 pipeline_audio 目录下超过 7 天的音频文件，并清空对应 PipelineTask 的 audio 字段。

建议每日定时执行，例如 crontab：
  0 3 * * * cd /path/to/llm_review_disscusion && python manage.py cleanup_pipeline_audio
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from pipeline.models import PipelineTask


class Command(BaseCommand):
    help = "删除流水线音频中超过 7 天的文件，并清空对应任务的 audio 引用"

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help="保留最近多少天内的音频（默认 7 天）",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="仅列出将删除的任务，不实际删除",
        )

    def handle(self, *args, **options):
        days = options["days"]
        dry_run = options["dry_run"]
        cutoff = timezone.now() - timedelta(days=days)

        tasks = PipelineTask.objects.filter(
            created_at__lt=cutoff,
            audio__isnull=False,
        ).exclude(audio="")

        count = tasks.count()
        if count == 0:
            self.stdout.write(self.style.SUCCESS(f"没有超过 {days} 天的流水线音频需要清理"))
            return

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"[dry-run] 将清理 {count} 个任务的音频（任务创建早于 {cutoff.isoformat()}）"
                )
            )
            for task in tasks[:10]:
                self.stdout.write(f"  - {task.id} ({task.audio.name})")
            if count > 10:
                self.stdout.write(f"  ... 还有 {count - 10} 个")
            return

        deleted_files = 0
        for task in tasks:
            if task.audio:
                try:
                    task.audio.delete(save=False)
                    deleted_files += 1
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"删除 {task.id} 的音频失败: {e}"))
            task.audio = None
            task.save(update_fields=["audio"])

        self.stdout.write(
            self.style.SUCCESS(f"已清理 {deleted_files} 个超过 {days} 天的流水线音频文件")
        )
