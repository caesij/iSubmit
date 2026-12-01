/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    document.addEventListener('DOMContentLoaded', function () {
        const roleField = document.getElementById('id_role');
        const facultyFields = document.getElementById('faculty-fields');
        const assignedPrograms = document.getElementById('id_assigned_programs');
        const assignmentForms = document.getElementById('assignment-forms');
        const addAssignmentButton = document.getElementById('add-assignment');
        const emptyTemplate = document.getElementById('empty-assignment-form');
        const totalForms = document.getElementById('id_assignments-TOTAL_FORMS');

        const optionsUrl = facultyFields.dataset.optionsUrl;

        function populateSelect(select, options, placeholder, selectedValue = '') {
            select.innerHTML = '';
            select.add(new Option(placeholder, ''));

            options.forEach(function (item) {
                select.add(new Option(item.label, item.value));
            });

            const selectedOptionExists = options.some(function (item) {
                return String(item.value) === String(selectedValue);
            });

            select.value = selectedOptionExists ? String(selectedValue) : '';
        }

        function getRowFields(row) {
            return {
                program: row.querySelector('select[name$="-program"]'),
                academicYear: row.querySelector('select[name$="-academic_year"]'),
                semester: row.querySelector('select[name$="-semester"]'),
                section: row.querySelector('select[name$="-program_section"]'),
                course: row.querySelector('select[name$="-course"]'),
            };
        }

        function clearDependentFields(row) {
            const fields = getRowFields(row);

            populateSelect(fields.academicYear, [], 'Select an academic year');
            populateSelect(fields.section, [], 'Select a section');
            populateSelect(fields.course, [], 'Select a course');
        }

        async function loadAssignmentOptions(row) {
            const fields = getRowFields(row);

            if (!fields.program.value) {
                clearDependentFields(row);
                return;
            }

            const selectedYear = fields.academicYear.value;
            const selectedSection = fields.section.value;
            const selectedCourse = fields.course.value;

            const params = new URLSearchParams({
                program: fields.program.value,
                academic_year: selectedYear,
            });

            try {
                const response = await fetch(
                    `${optionsUrl}?${params.toString()}`,
                    {
                        headers: {
                            'X-Requested-With': 'XMLHttpRequest',
                        },
                    }
                );

                if (!response.ok) {
                    throw new Error('Unable to load assignment options.');
                }

                const data = await response.json();

                populateSelect(
                    fields.academicYear,
                    data.academic_years,
                    'Select an academic year',
                    selectedYear
                );

                const validYear = fields.academicYear.value;
                populateSelect(
                    fields.section,
                    validYear ? data.sections : [],
                    'Select a section',
                    selectedSection
                );

                populateSelect(
                    fields.course,
                    data.courses,
                    'Select a course',
                    selectedCourse
                );
            } catch (error) {
                console.error(error);
            }
        }

        function refreshProgramOptions(row) {
            const fields = getRowFields(row);
            const previousProgram = fields.program.value;

            const selectedPrograms = Array.from(
                assignedPrograms.selectedOptions
            ).map(function (option) {
                return {
                    value: option.value,
                    label: option.textContent,
                };
            });

            populateSelect(
                fields.program,
                selectedPrograms,
                'Select a program',
                previousProgram
            );

            if (fields.program.value) {
                loadAssignmentOptions(row);
            } else {
                clearDependentFields(row);
            }
        }

        function bindAssignmentRow(row) {
            const fields = getRowFields(row);

            fields.program.addEventListener('change', function () {
                clearDependentFields(row);
                loadAssignmentOptions(row);
            });

            fields.academicYear.addEventListener('change', function () {
                populateSelect(
                    fields.section,
                    [],
                    'Select a section'
                );
                loadAssignmentOptions(row);
            });

            const removeButton = row.querySelector('.remove-assignment');
            removeButton.addEventListener('click', function () {
                const deleteCheckbox = row.querySelector('input[name$="-DELETE"]');
                if (deleteCheckbox) {
                    deleteCheckbox.checked = true;
                }
                row.hidden = true;
            });

            refreshProgramOptions(row);
        }

        function updateFacultyFields() {
            const facultyRoleIds = config.facultyRoleIds.split(',').map(value => value.trim()).filter(Boolean);

            const isFaculty = facultyRoleIds.includes(roleField.value);
            facultyFields.hidden = !isFaculty;

            if (isFaculty) {
                assignmentForms.querySelectorAll('.assignment-form').forEach(
                    refreshProgramOptions
                );
            }
        }

        assignedPrograms.addEventListener('change', function () {
            assignmentForms.querySelectorAll('.assignment-form').forEach(
                refreshProgramOptions
            );
        });

        addAssignmentButton.addEventListener('click', function () {
            const formIndex = parseInt(totalForms.value, 10);
            const formHTML = emptyTemplate.innerHTML.replace(
                /__prefix__/g,
                formIndex
            );

            const wrapper = document.createElement('div');
            wrapper.innerHTML = formHTML.trim();
            const newRow = wrapper.firstElementChild;

            assignmentForms.appendChild(newRow);
            totalForms.value = formIndex + 1;
            bindAssignmentRow(newRow);
        });

        assignmentForms.querySelectorAll('.assignment-form').forEach(
            bindAssignmentRow
        );

        roleField.addEventListener('change', updateFacultyFields);
        updateFacultyFields();
    });
})();
