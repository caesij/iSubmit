from django.contrib import admin

from programs.models import Program, ProgramCourse, ProgramSection


# Academic programs
@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ('program_name', 'short_name', 'duration_years', 'created_at', 'updated_at')
    search_fields = ('program_name', 'short_name')
    ordering = ('program_name',)
    readonly_fields = ('created_at', 'updated_at')


# Program sections
@admin.register(ProgramSection)
class ProgramSectionAdmin(admin.ModelAdmin):
    list_display = ('program', 'academic_year', 'year_level', 'section')
    list_filter = ('academic_year', 'program', 'year_level')
    search_fields = ('program__program_name', 'program__short_name', 'academic_year')
    list_select_related = ('program',)
    ordering = ('-academic_year', 'program', 'year_level', 'section')


# Program course assignments
@admin.register(ProgramCourse)
class ProgramCourseAdmin(admin.ModelAdmin):
    list_display = ('program', 'course', 'created_at')
    list_filter = ('program', 'created_at')
    search_fields = ('program__program_name', 'program__short_name', 'course__code', 'course__title')
    list_select_related = ('program', 'course')
    readonly_fields = ('created_at',)
