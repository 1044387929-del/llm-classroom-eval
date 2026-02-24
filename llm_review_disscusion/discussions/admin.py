from django.contrib import admin
from discussions.models import Discussion, Participant, Utterance

admin.site.register(Discussion)
admin.site.register(Participant)
admin.site.register(Utterance)

# Register your models here.
