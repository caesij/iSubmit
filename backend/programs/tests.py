from datetime import date
from types import SimpleNamespace

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase

from programs.forms import CourseForm, ProgramForm, academic_year_choices, current_academic_year
from programs.models import Program, ProgramSection
from submissions.models import ClassAssignment, Course


class AcademicYearSelectionTests(SimpleTestCase):
    def test_june_starts_the_new_academic_year(self):
        with self.settings(TIME_ZONE='Asia/Manila'):
            from unittest.mock import patch

            with patch('programs.forms.timezone.localdate', return_value=date(2026, 6, 1)):
                self.assertEqual(current_academic_year(), '2026-2027')

    def test_may_remains_in_the_previous_academic_year(self):
        from unittest.mock import patch

        with patch('programs.forms.timezone.localdate', return_value=date(2026, 5, 31)):
            self.assertEqual(current_academic_year(), '2025-2026')

    def test_academic_year_choices_keep_years_used_by_existing_sections(self):
        from unittest.mock import patch

        program = SimpleNamespace(
            sections=SimpleNamespace(
                all=lambda: [SimpleNamespace(academic_year='2018-2019')]
            )
        )
        with patch('programs.forms.current_academic_year', return_value='2026-2027'):
            choices = academic_year_choices(program)

        self.assertIn(('2018-2019', '2018-2019'), choices)
        self.assertIn(('2026-2027', '2026-2027'), choices)


class FormNormalizationTests(SimpleTestCase):
    def test_program_name_is_trimmed_and_internal_whitespace_is_collapsed(self):
        form = ProgramForm()
        form.cleaned_data = {'program_name': '  Bachelor   of   Science  '}

        self.assertEqual(form.clean_program_name(), 'Bachelor of Science')

    def test_program_short_name_is_trimmed_and_uppercased(self):
        form = ProgramForm()
        form.cleaned_data = {'short_name': '  bsit  '}

        self.assertEqual(form.clean_short_name(), 'BSIT')

    def test_course_code_is_trimmed_and_uppercased(self):
        form = CourseForm()
        form.cleaned_data = {'code': '  it101  '}

        self.assertEqual(form.clean_code(), 'IT101')

    def test_course_title_whitespace_is_normalized(self):
        form = CourseForm()
        form.cleaned_data = {'title': '  Introduction   to   Computing  '}

        self.assertEqual(form.clean_title(), 'Introduction to Computing')


class AcademicYearLevelValidationTests(SimpleTestCase):
    def test_program_section_year_level_must_be_at_least_one(self):
        field = ProgramSection._meta.get_field('year_level')

        with self.assertRaises(ValidationError):
            field.clean(0, None)

        self.assertEqual(field.clean(1, None), 1)

    def test_class_assignment_year_level_must_be_at_least_one(self):
        field = ClassAssignment._meta.get_field('year_level')

        with self.assertRaises(ValidationError):
            field.clean(0, None)

        self.assertEqual(field.clean(1, None), 1)

    def test_program_section_cannot_exceed_program_duration(self):
        program = Program(pk=1, duration_years=4)
        section = ProgramSection(
            program=program,
            academic_year='2026-2027',
            year_level=5,
            section=1,
        )

        with self.assertRaises(ValidationError) as context:
            section.clean()

        self.assertIn('year_level', context.exception.message_dict)


class CourseClassificationExclusivityTests(SimpleTestCase):
    def test_course_cannot_be_both_ojt_and_laboratory(self):
        course = Course(code='IT-OJT-LAB', title='Conflicting Classification', is_ojt=True, has_lab=True)

        with self.assertRaises(ValidationError) as context:
            course.clean()

        self.assertIn('has_lab', context.exception.message_dict)

    def test_ojt_course_is_valid_without_laboratory_classification(self):
        course = Course(code='IT-OJT', title='OJT Course', is_ojt=True, has_lab=False)
        course.clean()

    def test_laboratory_course_is_valid_without_ojt_classification(self):
        course = Course(code='IT-LAB', title='Laboratory Course', is_ojt=False, has_lab=True)
        course.clean()

    def test_regular_course_is_valid_with_neither_classification(self):
        course = Course(code='IT-REG', title='Regular Course', is_ojt=False, has_lab=False)
        course.clean()


class CourseClassificationDatabaseConstraintTests(TestCase):
    def test_database_rejects_course_with_both_classifications(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Course.objects.create(
                    code='IT-OJT-LAB',
                    title='Conflicting Classification',
                    is_ojt=True,
                    has_lab=True,
                )


class CourseClassificationFormTests(TestCase):
    def test_course_form_rejects_both_exclusive_classifications(self):
        form = CourseForm(data={
            'code': 'IT-OJT-LAB',
            'title': 'Conflicting Classification',
            'is_ojt': 'on',
            'has_lab': 'on',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('has_lab', form.errors)
