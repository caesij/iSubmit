/* Extracted without changing parser execution order. */
(() => {
    // Behaviour for the "Post requirements" checklist:
    // untick rows, add custom rows, show the NLP fields only when NLP validation is on.
    document.addEventListener('DOMContentLoaded', () => {
        const list = document.getElementById('checklist');
        const totalForms = document.querySelector('[name$="TOTAL_FORMS"]');
        const rowTemplate = document.getElementById('requirement-row-template');
        const toggleAll = document.getElementById('toggle-all');
        const addButton = document.getElementById('add-requirement');

        if (!list || !totalForms || !rowTemplate) return;

        // Finds a field of one row, e.g. field(row, 'include') -> <input name="form-3-include">
        const field = (row, name) => row.querySelector(`[name$="-${name}"]`);

        function refreshRow(row) {
            row.classList.toggle('is-excluded', !field(row, 'include').checked);
            const extraction = field(row, 'text_extraction_enabled');
            const validation = field(row, 'validation_enabled');
            if (!validation.dataset.serverLocked) validation.dataset.serverLocked = String(validation.disabled);
            const locked = validation.dataset.serverLocked === 'true';
            if (!extraction.checked && !locked) validation.checked = false;
            validation.disabled = locked || !extraction.checked;
            row.querySelector('[data-nlp-option]').classList.toggle('is-unavailable', validation.disabled);
            row.querySelector('[data-nlp-hint]').hidden = extraction.checked || locked;
            row.querySelector('[data-validation-box]').hidden = !validation.checked;
        }

        function refreshAll() {
            const rows = [...list.querySelectorAll('[data-row]')];
            rows.forEach(refreshRow);
            const selected = rows.filter(row => field(row, 'include').checked).length;
            toggleAll.checked = rows.length > 0 && selected === rows.length;
            toggleAll.indeterminate = selected > 0 && selected < rows.length;
        }

        // Any tick/untick inside the list updates the rows.
        list.addEventListener('change', refreshAll);

        // Remove button (only exists on custom rows). Gaps in the numbering are fine:
        // the server ignores rows that are missing.
        list.addEventListener('click', event => {
            const editButton = event.target.closest('[data-edit-title]');
            if (editButton) {
                const input = field(editButton.closest('[data-row]'), 'requirement_title');
                input.readOnly = !input.readOnly;
                input.tabIndex = input.readOnly ? -1 : 0;
                editButton.querySelector('span').textContent = input.readOnly ? 'Edit title' : 'Done';
                editButton.setAttribute('aria-expanded', String(!input.readOnly));
                if (!input.readOnly) { input.focus(); input.select(); }
                else { editButton.focus(); }
                return;
            }
            const removeButton = event.target.closest('[data-remove-row]');
            if (!removeButton) return;
            removeButton.closest('[data-row]').remove();
            refreshAll();
        });

        toggleAll.addEventListener('change', () => {
            list.querySelectorAll('[name$="-include"]').forEach(box => { box.checked = toggleAll.checked; });
            refreshAll();
        });

        // Copy the blank row, giving it the next form number.
        addButton.addEventListener('click', () => {
            const index = Number(totalForms.value);
            list.querySelector('[data-empty-note]')?.remove();
            list.insertAdjacentHTML('beforeend', rowTemplate.innerHTML.replaceAll('__prefix__', index));
            totalForms.value = index + 1;
            prepareTitles(list.lastElementChild);
            refreshAll();
            list.lastElementChild.querySelector('[data-edit-title]').focus();
        });

        function prepareTitles(scope) {
            scope.querySelectorAll('[name$="-applies_to"] option[value="REGULAR"]').forEach(option => {
                option.textContent = 'Regular courses';
            });
            scope.querySelectorAll('[name$="-requirement_title"]').forEach(input => {
                input.readOnly = true;
                input.tabIndex = -1;
                input.setAttribute('aria-label', 'Requirement title');
            });
            scope.querySelectorAll('[name$="-include"]').forEach(input => input.setAttribute('aria-label', 'Include requirement'));
        }
        list.addEventListener('keydown', event => {
            if (event.key === 'Enter' && event.target.matches('[name$="-requirement_title"]')) {
                event.preventDefault();
                const row = event.target.closest('[data-row]');
                event.target.readOnly = true;
                event.target.tabIndex = -1;
                const button = row.querySelector('[data-edit-title]');
                button.querySelector('span').textContent = 'Edit title';
                button.setAttribute('aria-expanded', 'false');
                button.focus();
            }
        });
        prepareTitles(list);
        refreshAll();
    });
})();
