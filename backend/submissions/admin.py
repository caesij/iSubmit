from django.contrib import admin

from submissions.models import (
    ClassAssignment,
    Course,
    DocumentMetadata,
    DocumentReview,
    DocumentRevision,
    DocumentSubmission,
    DraftUpload,
    Requirement,
    RequirementTemplate,
    SubmissionPeriod,
    UploadSlot,
)


# Submission periods
@admin.register(SubmissionPeriod)
class SubmissionPeriodAdmin(admin.ModelAdmin):
    list_display = ('academic_year', 'semester', 'status', 'deadline', 'created_by', 'created_at')
    list_filter = ('status', 'semester', 'academic_year')
    search_fields = ('academic_year', 'created_by__email')
    list_select_related = ('created_by',)
    ordering = ('-academic_year', '-semester')


# Submission requirements
@admin.register(Requirement)
class RequirementAdmin(admin.ModelAdmin):
    list_display = ('requirement_title', 'period', 'applies_to', 'is_required', 'status', 'order')
    list_filter = ('status', 'applies_to', 'is_required', 'text_extraction_enabled', 'validation_enabled')
    search_fields = ('requirement_title', 'period__academic_year')
    list_select_related = ('period',)
    ordering = ('period', 'order', 'id')


# Requirement templates
@admin.register(RequirementTemplate)
class RequirementTemplateAdmin(admin.ModelAdmin):
    list_display = ('requirement_title', 'applies_to', 'is_required', 'is_active', 'order')
    list_filter = ('applies_to', 'is_required', 'is_active', 'text_extraction_enabled', 'validation_enabled')
    search_fields = ('requirement_title',)
    ordering = ('order', 'id')


# Course catalogue
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'is_ojt', 'has_lab')
    list_filter = ('is_ojt', 'has_lab')
    search_fields = ('code', 'title')
    ordering = ('code',)


# Faculty class assignments
@admin.register(ClassAssignment)
class ClassAssignmentAdmin(admin.ModelAdmin):
    list_display = ('faculty', 'course', 'program', 'academic_year', 'semester', 'year_level', 'section')
    list_filter = ('academic_year', 'semester', 'program', 'course', 'year_level')
    search_fields = (
        'faculty__email',
        'faculty__first_name',
        'faculty__last_name',
        'course__code',
        'course__title',
        'program__program_name',
    )
    list_select_related = ('faculty', 'course', 'program')


# Faculty upload slots
@admin.register(UploadSlot)
class UploadSlotAdmin(admin.ModelAdmin):
    list_display = ('faculty', 'requirement', 'course', 'program', 'year_level', 'section', 'key')
    list_filter = ('requirement__period', 'program', 'course', 'year_level')
    search_fields = (
        'faculty__email',
        'faculty__first_name',
        'faculty__last_name',
        'requirement__requirement_title',
        'key',
    )
    list_select_related = ('faculty', 'requirement', 'course', 'program')


# Draft uploads
@admin.register(DraftUpload)
class DraftUploadAdmin(admin.ModelAdmin):
    list_display = ('faculty', 'requirement', 'slot', 'draft_created_at', 'draft_updated_at')
    list_filter = ('draft_created_at', 'draft_updated_at', 'requirement__period')
    search_fields = (
        'faculty__email',
        'faculty__first_name',
        'faculty__last_name',
        'requirement__requirement_title',
    )
    list_select_related = ('faculty', 'requirement', 'slot')


# Document submissions
@admin.register(DocumentSubmission)
class DocumentSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        'faculty',
        'requirement',
        'status',
        'initially_submitted_at',
        'reviewed_at',
        'approved_at',
        'is_archived',
    )
    list_filter = ('status', 'is_archived', 'is_pinned', 'initially_submitted_at', 'approved_at')
    search_fields = (
        'faculty__email',
        'faculty__first_name',
        'faculty__last_name',
        'requirement__requirement_title',
    )
    list_select_related = ('faculty', 'requirement', 'slot', 'reviewed_by', 'approved_by')
    date_hierarchy = 'initially_submitted_at'


# Document revisions
@admin.register(DocumentRevision)
class DocumentRevisionAdmin(admin.ModelAdmin):
    list_display = ('submission', 'version_number', 'uploaded_at')
    list_filter = ('uploaded_at',)
    search_fields = (
        'submission__faculty__email',
        'submission__requirement__requirement_title',
    )
    list_select_related = ('submission', 'submission__faculty', 'submission__requirement')
    ordering = ('-uploaded_at',)


# Document reviews
@admin.register(DocumentReview)
class DocumentReviewAdmin(admin.ModelAdmin):
    list_display = ('revision', 'reviewed_by', 'reviewed_at')
    list_filter = ('reviewed_at',)
    search_fields = (
        'revision__submission__faculty__email',
        'revision__submission__requirement__requirement_title',
        'reviewed_by__email',
    )
    list_select_related = ('revision', 'reviewed_by')
    ordering = ('-reviewed_at',)


# Document extraction and validation metadata
@admin.register(DocumentMetadata)
class DocumentMetadataAdmin(admin.ModelAdmin):
    list_display = (
        'original_filename',
        'faculty',
        'requirement',
        'version_number',
        'text_extraction_status',
        'validation_status',
        'updated_at',
    )
    list_filter = ('text_extraction_status', 'validation_status', 'created_at', 'updated_at')
    search_fields = (
        'original_filename',
        'faculty__email',
        'faculty__first_name',
        'faculty__last_name',
        'requirement__requirement_title',
    )
    list_select_related = ('faculty', 'requirement', 'draft', 'submission')
    ordering = ('-created_at',)
