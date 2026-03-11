from django.contrib import admin
from school.models import Class, Student, Teacher, ClassTeacher, StudentVoiceProfile

admin.site.register(Class)
admin.site.register(Student)
admin.site.register(Teacher)
admin.site.register(ClassTeacher)
admin.site.register(StudentVoiceProfile)

# Register your models here.
