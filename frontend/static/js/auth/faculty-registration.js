// (temporary) Dynamic teaching-assignment controls for public Faculty onboarding.
document.addEventListener('DOMContentLoaded', () => {
    const root = document.querySelector('[data-faculty-registration]');
    if (!root) return;

    const optionsUrl = root.dataset.optionsUrl;
    const assignedPrograms = root.querySelector('#id_assigned_programs');
    const assignmentForms = root.querySelector('[data-assignment-forms]');
    const addButton = root.querySelector('[data-add-assignment]');
    const emptyTemplate = root.querySelector('[data-empty-assignment-template]');
    const totalForms = root.querySelector('#id_assignments-TOTAL_FORMS');
    const submitButton = root.querySelector('.faculty-registration-submit');

    const populateSelect = (select, options, placeholder, selectedValue = '') => {
        select.replaceChildren(new Option(placeholder, ''));
        options.forEach(option => select.add(new Option(option.label, option.value)));
        const exists = options.some(option => String(option.value) === String(selectedValue));
        select.value = exists ? String(selectedValue) : '';
    };

    const rowFields = row => ({
        program: row.querySelector('select[name$="-program"]'),
        academicYear: row.querySelector('select[name$="-academic_year"]'),
        semester: row.querySelector('select[name$="-semester"]'),
        section: row.querySelector('select[name$="-program_section"]'),
        course: row.querySelector('select[name$="-course"]'),
    });

    const selectedProgramIds = () => Array.from(assignedPrograms.selectedOptions).map(option => option.value);

    const refreshProgramChoices = row => {
        const fields = rowFields(row);
        const selectedProgram = fields.program.value;
        const allowedOptions = Array.from(assignedPrograms.selectedOptions).map(option => ({
            value: option.value,
            label: option.textContent,
        }));
        populateSelect(fields.program, allowedOptions, 'Select a program', selectedProgram);
        if (fields.program.value) loadAssignmentOptions(row);
        else {
            populateSelect(fields.academicYear, [], 'Select an academic year');
            populateSelect(fields.section, [], 'Select a section');
            populateSelect(fields.course, [], 'Select a course');
        }
    };

    const loadAssignmentOptions = async row => {
        const fields = rowFields(row);
        if (!fields.program.value) return;

        const selectedYear = fields.academicYear.value;
        const selectedSection = fields.section.value;
        const selectedCourse = fields.course.value;
        const params = new URLSearchParams({
            program: fields.program.value,
            academic_year: selectedYear,
        });
        selectedProgramIds().forEach(id => params.append('assigned_programs', id));

        try {
            const response = await fetch(`${optionsUrl}?${params.toString()}`, {
                headers: {'X-Requested-With': 'XMLHttpRequest'},
                credentials: 'same-origin',
            });
            if (!response.ok) throw new Error('Unable to load teaching-assignment options.');
            const data = await response.json();
            populateSelect(fields.academicYear, data.academic_years, 'Select an academic year', selectedYear);
            populateSelect(fields.section, fields.academicYear.value ? data.sections : [], 'Select a section', selectedSection);
            populateSelect(fields.course, data.courses, 'Select a course', selectedCourse);
        } catch (error) {
            console.error(error);
        }
    };

    const bindRow = row => {
        const fields = rowFields(row);
        fields.program.addEventListener('change', () => {
            populateSelect(fields.academicYear, [], 'Select an academic year');
            populateSelect(fields.section, [], 'Select a section');
            populateSelect(fields.course, [], 'Select a course');
            loadAssignmentOptions(row);
        });
        fields.academicYear.addEventListener('change', () => {
            populateSelect(fields.section, [], 'Select a section');
            loadAssignmentOptions(row);
        });
        row.querySelector('[data-remove-assignment]').addEventListener('click', () => {
            row.remove();
            reindexAssignmentRows();
        });
        refreshProgramChoices(row);
    };

    const reindexAssignmentRows = () => {
        const rows = Array.from(assignmentForms.querySelectorAll('[data-assignment-row]'));
        rows.forEach((row, index) => {
            row.querySelectorAll('[name], [id], [for]').forEach(element => {
                ['name', 'id', 'for'].forEach(attribute => {
                    const value = element.getAttribute(attribute);
                    if (value) {
                        element.setAttribute(attribute, value.replace(/assignments-\d+-/g, `assignments-${index}-`));
                    }
                });
            });
        });
        totalForms.value = String(rows.length);
    };

    assignedPrograms.addEventListener('change', () => {
        assignmentForms.querySelectorAll('[data-assignment-row]').forEach(refreshProgramChoices);
    });

    addButton.addEventListener('click', () => {
        const index = Number.parseInt(totalForms.value, 10);
        const html = emptyTemplate.innerHTML.replace(/__prefix__/g, String(index));
        const container = document.createElement('div');
        container.innerHTML = html.trim();
        const row = container.firstElementChild;
        assignmentForms.appendChild(row);
        totalForms.value = String(index + 1);
        bindRow(row);
    });

    assignmentForms.querySelectorAll('[data-assignment-row]').forEach(bindRow);

    root.querySelector('form').addEventListener('submit', () => {
        if (submitButton) {
            submitButton.disabled = true;
            submitButton.textContent = 'Submitting…';
        }
    });
});
