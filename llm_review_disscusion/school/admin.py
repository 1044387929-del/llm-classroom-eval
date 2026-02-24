from django.contrib import admin
from school.models import Class, Student, Teacher, ClassTeacher

admin.site.register(Class)
admin.site.register(Student)
admin.site.register(Teacher)
admin.site.register(ClassTeacher)

# Register your models here.
