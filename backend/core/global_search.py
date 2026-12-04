from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.urls import reverse

from admin_staff_portal.helpers.doc_repo_search import order_by_submitted_at, search_documents
from core.search_utils import all_terms_query
from submissions.helpers import get_faculty_assigned_requirements
from submissions.models import DocumentSubmission, Requirement
from role_management.models import Role
from user_management.services import get_manageable_users

User = get_user_model()

RESULT_LIMIT = 8
FACULTY_SEARCH_FIELDS = ('faculty__first_name', 'faculty__middle_name', 'faculty__last_name')

# Every destination is paired with the permission that protects it.
# The audience separates the two portals while still supporting
# custom administrative roles through their assigned permissions.
_NAVIGATION_ITEMS = (
    
    # Administrative dashboards
    ('Management Dashboard', 'admin_staff_portal:management_dashboard', ('management dashboard', 'management', 'dashboard', 'home'), 'access_admin_dashboard', 'admin'),
    ('Reviewer Dashboard', 'admin_staff_portal:reviewer_dashboard', ('reviewer dashboard', 'reviewer', 'review', 'dashboard', 'home'), 'access_staff_dashboard', 'admin'),
    
    # Document management
    ('Document Repository', 'admin_staff_portal:document_repo', ('documents', 'document repository', 'approved documents'), 'access_document_repository', 'admin'),
    ('Document Archive', 'admin_staff_portal:document_archive', ('document archive', 'archive', 'archived documents'), 'access_document_archive', 'admin'),
    ('Submission Requirements', 'admin_staff_portal:requirements_list', ('submission requirements', 'submission bin', 'requirements'), 'access_submission_requirements', 'admin'),
    ('Faculty Submissions', 'admin_staff_portal:faculty_submissions_list', ('faculty submissions', 'review submissions'), 'access_faculty_submissions', 'admin'),
    
    # User and program management
    ('User Management', 'user_management:user_list', ('users', 'user management', 'staff management', 'faculty management'), 'access_user_management', 'admin'),
    ('Program Management', 'programs:program_list', ('programs', 'program management', 'sections'), 'access_program_management', 'admin'),
    ('Course Catalogue', 'programs:course_list', ('course catalogue', 'course catalog', 'catalogue', 'catalog', 'course list', 'courses'), 'access_program_management', 'admin'),
    
    # Reports and monitoring
    ('Compliance Reports', 'admin_staff_portal:compliance_report', ('compliance', 'compliance reports', 'reports'), 'access_compliance_reports', 'admin'),
    ('Audit Trail', 'audits:audit_trail', ('audit trail', 'audit logs', 'activity logs', 'administrative activity'), 'access_audit_trail', 'admin'),
    ('Access Attempts', 'audits:access_attempts', ('access attempts', 'login attempts', 'failed login attempts', 'failed logins', 'sign-in attempts', 'django axes', 'axes attempts'), 'access_audit_trail', 'admin'),
    
    # Notifications
    ('System Notifications', 'notifications:create_system_notification', ('system notifications', 'announcements', 'create announcement'), 'create_system_notifications', 'admin'),
    ('Notifications', 'notifications:notification_list', ('notifications', 'inbox'), None, 'all'),
    
    # Administrative settings
    ('Preferences', 'admin_staff_portal:preferences', ('settings', 'preferences'), 'access_preferences', 'admin'),
    ('Notification Settings', 'admin_staff_portal:notification_settings', ('notification settings',), 'access_preferences', 'admin'),
    ('Account & Security', 'admin_staff_portal:account_and_security', ('account security', 'accounts and security', 'password'), 'access_account_security', 'admin'),
    ('Change Password', 'admin_staff_portal:account_and_security', ('change password', 'password change', 'update password', 'change my password'), 'access_account_security', 'admin', 'change-password'),
    ('Login Activity', 'admin_staff_portal:account_and_security', ('login activity', 'recent logins', 'active sessions', 'login sessions', 'device activity'), 'access_account_security', 'admin', 'login-activity'),
    ('Profile', 'admin_staff_portal:profile', ('profile', 'my profile'), 'access_profile', 'admin'),
    
    # Superuser-only module
    ('Role Management', 'role_management:role_management', ('roles', 'role management', 'permissions'), None, 'superuser'),
    
    # Faculty portal
    ('Dashboard', 'faculty_portal:dashboard', ('dashboard', 'home'), 'access_faculty_dashboard', 'faculty'),
    ('Submission Bin', 'faculty_portal:upload_files', ('submission bin', 'upload files', 'requirements'), 'access_faculty_submission_bin', 'faculty'),
    ('My Submissions', 'faculty_portal:my_submissions', ('my submissions', 'submission history'), 'access_my_submissions', 'faculty'),
    ('My Documents', 'faculty_portal:all_documents', ('my documents', 'all documents', 'documents'), 'access_my_documents', 'faculty'),
    ('Pinned Documents', 'faculty_portal:pinned_documents', ('pinned documents', 'pinned'), 'access_my_documents', 'faculty'),
    ('Preferences', 'faculty_portal:preferences', ('settings', 'preferences'), 'access_preferences', 'faculty'),
    ('Notification Settings', 'faculty_portal:notification_settings', ('notification settings',), 'access_preferences', 'faculty'),
    ('Notification Channels', 'faculty_portal:notification_channel', ('notification channels',), 'access_preferences', 'faculty'),
    ('Account & Security', 'faculty_portal:account_and_security', ('account security', 'accounts and security', 'password'), 'access_account_security', 'faculty'),
    ('Change Password', 'faculty_portal:account_and_security', ('change password', 'password change', 'update password', 'change my password'), 'access_account_security', 'faculty', 'change-password'),
    ('Login Activity', 'faculty_portal:account_and_security', ('login activity', 'recent logins', 'active sessions', 'login sessions', 'device activity'), 'access_account_security', 'faculty', 'login-activity'),
    ('Profile', 'faculty_portal:profile', ('profile', 'my profile'), 'access_profile', 'faculty'),
)


def _has_page_access(user, codename):
    if not codename:
        return False
    return user.has_perm(f'{user._meta.app_label}.{codename}')


def _is_faculty(user):
    return bool(getattr(user, 'is_faculty', False))


def dashboard_url_for(user):
    if user.is_superuser:
        return (
            'admin_staff_portal:reviewer_dashboard'
            if user.preferred_dashboard == User.DashboardChoice.REVIEWER
            else 'admin_staff_portal:management_dashboard'
        )

    if _is_faculty(user):
        if _has_page_access(user, 'access_faculty_dashboard'):
            return 'faculty_portal:dashboard'
        return None

    preferred_dashboard = getattr(user, 'preferred_dashboard', None)
    preferred_destination = {
        User.DashboardChoice.MANAGEMENT: (
            'access_admin_dashboard',
            'admin_staff_portal:management_dashboard',
        ),
        User.DashboardChoice.REVIEWER: (
            'access_staff_dashboard',
            'admin_staff_portal:reviewer_dashboard',
        ),
    }.get(preferred_dashboard)

    if preferred_destination:
        permission, destination = preferred_destination
        if _has_page_access(user, permission):
            return destination

    if _has_page_access(user, 'access_admin_dashboard'):
        return 'admin_staff_portal:management_dashboard'
    if _has_page_access(user, 'access_staff_dashboard'):
        return 'admin_staff_portal:reviewer_dashboard'
    return None


def can_use_advanced_search(user):
    if _is_faculty(user):
        return False
    return any(
        _has_page_access(user, code)
        for code in (
            'access_user_management',
            'access_faculty_submissions',
            'access_document_repository',
            'access_document_archive',
        )
    )


def _visible_requirements(user):
    if _is_faculty(user):
        if not _has_page_access(user, 'access_faculty_submission_bin'):
            return Requirement.objects.none()
        submitted_requirement_ids = (
            DocumentSubmission.objects.filter(faculty=user, requirement_id__isnull=False)
            .exclude(status=DocumentSubmission.SubmissionStatus.NEEDS_REVISION)
            .values('requirement_id')
        )
        return get_faculty_assigned_requirements(user).exclude(pk__in=submitted_requirement_ids)
    if _has_page_access(user, 'access_submission_requirements'):
        return Requirement.objects.all()
    return Requirement.objects.none()


def _visible_documents(user):
    documents = (
        DocumentSubmission.objects.select_related(
            'requirement__period', 'faculty', 'faculty__faculty_profile', 'slot__program', 'slot__course'
        ).filter(requirement__requirement_title__isnull=False)
    )

    if _is_faculty(user):
        if _has_page_access(user, 'access_my_submissions'):
            return documents.filter(faculty=user, is_archived=False)
        if _has_page_access(user, 'access_my_documents'):
            return documents.filter(
                faculty=user,
                is_archived=False,
                status=DocumentSubmission.SubmissionStatus.APPROVED,
            )
        return documents.none()

    visibility = Q(pk__in=[])
    if _has_page_access(user, 'access_faculty_submissions'):
        visibility |= Q(is_archived=False)
    elif _has_page_access(user, 'access_document_repository'):
        visibility |= Q(is_archived=False, status=DocumentSubmission.SubmissionStatus.APPROVED)
    if _has_page_access(user, 'access_document_archive'):
        visibility |= Q(is_archived=True, status=DocumentSubmission.SubmissionStatus.APPROVED)
    return documents.filter(visibility)


def _navigation_results(user, query):
    normalized_query = ' '.join(query.casefold().split())
    terms = normalized_query.split()
    if not terms:
        return []

    faculty_user = _is_faculty(user)
    selected_dashboard = dashboard_url_for(user)
    matches = []

    for position, navigation_item in enumerate(_NAVIGATION_ITEMS):
        label, route_name, keywords, permission, audience = navigation_item[:5]
        anchor = navigation_item[5] if len(navigation_item) > 5 else ''

        # Portal visibility
        if audience == 'faculty' and not faculty_user:
            continue
        if audience == 'admin' and faculty_user:
            continue
        if audience == 'superuser' and not user.is_superuser:
            continue

        # Show only the dashboard assigned to this account
        if route_name in (
            'admin_staff_portal:management_dashboard',
            'admin_staff_portal:reviewer_dashboard',
        ) and route_name != selected_dashboard:
            continue

        # Permission validation
        if audience != 'all' and permission and not _has_page_access(user, permission):
            continue

        normalized_label = label.casefold()
        searchable = f'{label} {" ".join(keywords)}'.casefold()

        # Every search term must match
        if not all(term in searchable for term in terms):
            continue

        # Relevance ranking
        if normalized_label == normalized_query:
            relevance = 0
        elif normalized_label.startswith(normalized_query):
            relevance = 1
        elif normalized_query in normalized_label:
            relevance = 2
        else:
            relevance = 3

        destination = reverse(route_name)
        if anchor:
            destination = f'{destination}#{anchor}'

        matches.append((relevance, position, {'label': label, 'category': 'Pages', 'url': destination}))

    matches.sort(key=lambda item: (item[0], item[1]))
    return [result for _relevance, _position, result in matches]


def _document_navigation_target(user, document):
    approved = document.status == DocumentSubmission.SubmissionStatus.APPROVED

    if _is_faculty(user):
        if approved and _has_page_access(user, 'access_my_documents'):
            return 'faculty_portal:document_file_view_all', 'My Documents'
        if _has_page_access(user, 'access_my_submissions'):
            return 'faculty_portal:view_my_submitted_document', 'My Submissions'
        return None, None

    if approved and document.is_archived and _has_page_access(user, 'access_document_archive'):
        return 'admin_staff_portal:document_file_view', 'Document Archive'
    if approved and _has_page_access(user, 'access_document_repository'):
        return 'admin_staff_portal:document_file_view', 'Document Repository'
    if _has_page_access(user, 'access_faculty_submissions'):
        return 'admin_staff_portal:review_submission', 'Faculty Submissions'
    return None, None


def _document_search_result(user, document, manageable_role_ids):
    route_name, module = _document_navigation_target(user, document)
    if not route_name:
        return None

    title = document.requirement.requirement_title or 'Untitled Document'
    faculty = document.faculty
    faculty_name = ''
    if faculty:
        faculty_name = ' '.join(
            part.strip()
            for part in (faculty.first_name, faculty.middle_name, faculty.last_name)
            if part and part.strip()
        ) or faculty.email or faculty.get_username()

    faculty_url = ''
    if faculty and _has_page_access(user, 'access_user_management') and faculty.role_id in manageable_role_ids:
        faculty_url = (
            f'{reverse("user_management:user_list")}?'
            f'{urlencode({"role": faculty.role_id, "q": faculty_name})}'
        )

    return {
        'id': str(document.pk),
        'label': title,
        'faculty_name': faculty_name or 'Unknown Faculty',
        'faculty_url': faculty_url,
        'module': module,
        'is_late': document.is_late,
        'url': reverse(route_name, args=[document.pk]),
    }


def _faculty_search_results(user, query, manageable_role_ids, limit=None):
    if _is_faculty(user) or not _has_page_access(user, 'access_user_management') or not query:
        return []

    faculty_role_id = (
        Role.objects.filter(code=Role.Code.FACULTY, is_default=True)
        .values_list('pk', flat=True)
        .first()
    )
    if faculty_role_id is None or faculty_role_id not in manageable_role_ids:
        return []

    faculty_queryset = (
        User.objects.filter(role_id=faculty_role_id)
        .filter(all_terms_query(query, 'first_name', 'middle_name', 'last_name', 'email'))
        .order_by('last_name', 'first_name', 'pk')
    )
    if limit is not None:
        faculty_queryset = faculty_queryset[:limit]

    return [
        {
            'label': faculty.get_full_name().strip() or faculty.email or faculty.get_username(),
            'category': 'Faculty',
            'url': (
                f'{reverse("user_management:user_list")}?'
                f'{urlencode({"role": faculty.role_id, "q": faculty.get_full_name()})}'
            ),
        }
        for faculty in faculty_queryset
    ]


def search_portal(user, query='', limit=None, faculty_name='', document_title=''):
    query = ' '.join((query or '').split())
    faculty_name = ' '.join((faculty_name or '').split())
    document_title = ' '.join((document_title or '').split())

    has_advanced_access = can_use_advanced_search(user)
    if not has_advanced_access:
        faculty_name = ''
        document_title = ''

    if not any((query, faculty_name, document_title)):
        return {'pages': [], 'faculty': [], 'requirements': [], 'documents': []}

    # Navigation results
    pages = _navigation_results(user, query) if query else []
    if limit is not None:
        pages = pages[:limit]

    # Determine which roles the user is permitted to manage
    manageable_role_ids = (
        set(get_manageable_users(user).order_by().values_list('role_id', flat=True).distinct())
        if _has_page_access(user, 'access_user_management')
        else set()
    )

    # Faculty results
    faculty = _faculty_search_results(user, query, manageable_role_ids, limit=limit)

    # Requirement results
    requirements = []
    if query:
        requirement_queryset = _visible_requirements(user).filter(all_terms_query(query, 'requirement_title'))
        requirement_url_name = (
            'faculty_portal:upload_files'
            if _is_faculty(user)
            else 'admin_staff_portal:requirements_list'
        )
        requirement_results = requirement_queryset.order_by('-updated_at', 'requirement_title').values(
            'id', 'requirement_title'
        )
        if limit is not None:
            requirement_results = requirement_results[:limit]

        requirements = [
            {
                'id': item['id'],
                'label': item['requirement_title'],
                'category': 'Requirements',
                'url': f'{reverse(requirement_url_name)}?{urlencode({"q": item["requirement_title"]})}',
            }
            for item in requirement_results
        ]

    # Document results
    documents = []
    should_search_documents = bool(query) or bool(has_advanced_access and (faculty_name or document_title))
    if should_search_documents:
        document_queryset = _visible_documents(user)
        if query:
            document_queryset = search_documents(document_queryset, query)
        if faculty_name:
            document_queryset = document_queryset.filter(all_terms_query(faculty_name, *FACULTY_SEARCH_FIELDS))
        if document_title:
            document_queryset = document_queryset.filter(all_terms_query(document_title, 'requirement__requirement_title'))
        if not query:
            document_queryset = order_by_submitted_at(document_queryset).order_by('-effective_submitted_at', 'requirement__requirement_title')
        if limit is not None:
            document_queryset = document_queryset[:limit]

        documents = [
            result
            for result in (
                _document_search_result(user, document, manageable_role_ids)
                for document in document_queryset
            )
            if result is not None
        ]

    return {
        'pages': pages, 
        'faculty': faculty, 
        'requirements': requirements, 
        'documents': documents
    }
