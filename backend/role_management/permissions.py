ROLE_GROUP_NAMES = {
    'ADMIN': 'Admin',
    'STAFF': 'Staff',
    'FACULTY': 'Faculty',
}

ADMIN_SIDE_ROLE_CODES = frozenset({'ADMIN', 'STAFF'})
ALL_ROLE_CODES = frozenset(ROLE_GROUP_NAMES)

COMMON_DEFAULT_PERMISSION_CODES = (
    'access_preferences',
    'access_account_security',
    'access_profile',
)

PERMISSION_PAGES = (
    {
        'key': 'management_dashboard',
        'title': 'Management Dashboard',
        'description': 'Access the management dashboard.',
        'access_codename': 'access_admin_dashboard',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (),
    },
    {
        'key': 'reviewer_dashboard',
        'title': 'Reviewer Dashboard',
        'description': 'Access the reviewer dashboard.',
        'access_codename': 'access_staff_dashboard',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (),
    },
    {
        'key': 'faculty_dashboard',
        'title': 'Faculty Dashboard',
        'description': 'Access the faculty dashboard.',
        'access_codename': 'access_faculty_dashboard',
        'available_to': frozenset({'FACULTY'}),
        'operations': (),
    },
    {
        'key': 'user_management',
        'title': 'User Management',
        'description': 'Access the user account management module.',
        'access_codename': 'access_user_management',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (),
    },
    {
        'key': 'program_management',
        'title': 'Program Management',
        'description': 'Manage programs, sections, and courses.',
        'access_codename': 'access_program_management',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (
            {
                'codename': 'manage_programs',
                'label': 'Manage Programs and Courses',
                'description': 'Create, edit, and remove programs, sections, and courses.',
            },
        ),
    },
    {
        'key': 'submission_requirements',
        'title': 'Submission Requirements',
        'description': 'Manage submission periods and their requirements.',
        'access_codename': 'access_submission_requirements',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (
            {
                'codename': 'manage_submission_bins',
                'label': 'Manage Submission Requirements',
                'description': 'Create and edit submission periods and requirements.',
            },
        ),
    },
    {
        'key': 'faculty_submissions',
        'title': 'Faculty Submissions',
        'description': 'View and process submitted faculty documents.',
        'access_codename': 'access_faculty_submissions',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (
            {
                'codename': 'review_faculty_submissions',
                'label': 'Review Faculty Submissions',
                'description': 'Move submissions through the review process.',
            },
            {
                'codename': 'return_for_revisions',
                'label': 'Return for Revisions',
                'description': 'Return a submission with remarks.',
                'requires': ('review_faculty_submissions',),
            },
            {
                'codename': 'approve_submissions',
                'label': 'Approve Submissions',
                'description': 'Approve eligible faculty submissions.',
            },
        ),
    },
    {
        'key': 'document_repository',
        'title': 'Document Repository',
        'description': 'View approved documents in the repository.',
        'access_codename': 'access_document_repository',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (),
    },
    {
        'key': 'document_archive',
        'title': 'Document Archive',
        'description': 'View and manage archived documents.',
        'access_codename': 'access_document_archive',
        'available_to': frozenset({'ADMIN'}),
        'operations': (
            {
                'codename': 'manage_document_archive',
                'label': 'Manage Document Archive',
                'description': 'Archive, restore, and permanently delete approved documents.',
            },
        ),
    },
    {
        'key': 'faculty_submission_bin',
        'title': 'Faculty Submission Bin',
        'description': 'Access assigned submission requirements and uploaded files.',
        'access_codename': 'access_faculty_submission_bin',
        'available_to': frozenset({'FACULTY'}),
        'operations': (
            {
                'codename': 'upload_documents',
                'label': 'Upload Documents',
                'description': 'Upload documents to assigned requirements.',
            },
            {
                'codename': 'submit_documents',
                'label': 'Submit Documents',
                'description': 'Submit completed documents for review.',
            },
            {
                'codename': 'replace_documents',
                'label': 'Replace Documents',
                'description': 'Replace an uploaded document.',
            },
            {
                'codename': 'remove_documents',
                'label': 'Remove Documents',
                'description': 'Remove an uploaded document.',
            },
            {
                'codename': 'retry_document_extraction',
                'label': 'Retry Text Extraction',
                'description': 'Retry extraction for an uploaded document.',
            },
            {
                'codename': 'resubmit_documents',
                'label': 'Prepare Revision Uploads',
                'description': 'Prepare replacement uploads for returned submissions.',
            },
        ),
    },
    {
        'key': 'my_submissions',
        'title': 'My Submissions',
        'description': 'View personal submission records.',
        'access_codename': 'access_my_submissions',
        'available_to': frozenset({'FACULTY'}),
        'operations': (),
    },
    {
        'key': 'my_documents',
        'title': 'My Documents',
        'description': 'View approved and pinned documents.',
        'access_codename': 'access_my_documents',
        'available_to': frozenset({'FACULTY'}),
        'operations': (
            {
                'codename': 'toggle_document_pin',
                'label': 'Pin or Unpin Documents',
                'description': 'Add or remove documents from the pinned list.',
            },
        ),
    },
    {
        'key': 'system_notifications',
        'title': 'System Notifications',
        'description': 'Create and send system-wide announcements.',
        'access_codename': 'access_system_notifications',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (
            {
                'codename': 'create_system_notifications',
                'label': 'Create System Notifications',
                'description': 'Compose and send system-wide announcements.',
            },
            {
                'codename': 'send_deadline_reminders',
                'label': 'Send Deadline Reminders',
                'description': 'Manually send deadline reminders to faculty members with outstanding requirements.',
            },
        ),
    },
    {
        'key': 'compliance_reports',
        'title': 'Compliance Reports',
        'description': 'Generate printable faculty compliance and document submission reports.',
        'access_codename': 'access_compliance_reports',
        'available_to': frozenset({'ADMIN', 'STAFF'}),
        'operations': (
            {
                'codename': 'generate_compliance_reports',
                'label': 'Generate Compliance Reports',
                'description': 'View and print the faculty compliance report.',
            },
        ),
    },
    {
        'key': 'access_attempts',
        'title': 'Access Attempts',
        'description': 'Review failed sign-in attempts and clear eligible account lockouts.',
        'access_codename': 'access_attempts_module',
        'available_to': frozenset({'ADMIN'}),
        'operations': (),
    },
    {
        'key': 'preferences',
        'title': 'Preferences',
        'description': 'View and update personal preferences.',
        'access_codename': 'access_preferences',
        'available_to': ALL_ROLE_CODES,
        'operations': (),
    },
    {
        'key': 'account_security',
        'title': 'Account & Security',
        'description': 'Manage account security settings.',
        'access_codename': 'access_account_security',
        'available_to': ALL_ROLE_CODES,
        'operations': (),
    },
    {
        'key': 'profile',
        'title': 'Profile',
        'description': 'View and update account profile information.',
        'access_codename': 'access_profile',
        'available_to': ALL_ROLE_CODES,
        'operations': (),
    },
)

PAGE_PERMISSION_CODES = tuple(
    page['access_codename'] for page in PERMISSION_PAGES
)

OPERATION_PARENT_PAGES = {
    operation['codename']: page['access_codename']
    for page in PERMISSION_PAGES
    for operation in page['operations']
}

OPERATION_PERMISSION_CODES = tuple(OPERATION_PARENT_PAGES)

ALL_PERMISSION_CODES = tuple(
    dict.fromkeys(PAGE_PERMISSION_CODES + OPERATION_PERMISSION_CODES)
)

PERMISSION_DETAILS = {
    page['access_codename']: (page['title'], page['description'])
    for page in PERMISSION_PAGES
}
PERMISSION_DETAILS.update({
    operation['codename']: (operation['label'], operation['description'])
    for page in PERMISSION_PAGES
    for operation in page['operations']
})

ADMIN_DEFAULT_PERMISSION_CODES = tuple(
    codename
    for page in PERMISSION_PAGES
    if 'ADMIN' in page['available_to'] and page['key'] != 'reviewer_dashboard'
    for codename in (
        page['access_codename'],
        *(operation['codename'] for operation in page['operations']),
    )
)

DEFAULT_ROLE_PERMISSIONS = {
    'ADMIN': ADMIN_DEFAULT_PERMISSION_CODES,
    
    'STAFF': (
        'access_staff_dashboard',
        'access_user_management',
        'access_program_management',
        'manage_programs',
        'access_submission_requirements',
        'manage_submission_bins',
        'access_faculty_submissions',
        'review_faculty_submissions',
        'return_for_revisions',
        'access_document_repository',
        'access_preferences',
        'access_account_security',
        'access_profile',
        'access_system_notifications',
        'create_system_notifications',
        'send_deadline_reminders',
        'access_compliance_reports',
        'generate_compliance_reports',
    ),
    
    'FACULTY': (
        'access_faculty_dashboard',
        'access_faculty_submission_bin',
        'upload_documents',
        'submit_documents',
        'replace_documents',
        'remove_documents',
        'retry_document_extraction',
        'resubmit_documents',
        'access_my_submissions',
        'access_my_documents',
        'toggle_document_pin',
        'access_preferences',
        'access_account_security',
        'access_profile',
    ),
}

PERMISSION_SECTIONS = (
    (
        'Page Access',
        tuple(
            (
                page['access_codename'],
                page['title'],
                page['description'],
            )
            for page in PERMISSION_PAGES
        ),
    ),
    (
        'Operations',
        tuple(
            (
                operation['codename'],
                operation['label'],
                operation['description'],
            )
            for page in PERMISSION_PAGES
            for operation in page['operations']
        ),
    ),
)
