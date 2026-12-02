document.addEventListener('DOMContentLoaded', () => {
    // Course classifications are mutually exclusive: OJT, Laboratory, or neither (regular).
    document.addEventListener('change', event => {
        const changedField = event.target.closest('[data-course-exclusive]');
        if (!changedField || !changedField.checked) return;

        const group = changedField.closest('[data-course-exclusive-group]');
        group?.querySelectorAll('[data-course-exclusive]').forEach(field => {
            if (field !== changedField) field.checked = false;
        });
    });

    const search = document.querySelector('[data-course-search]');
    const rows = Array.from(document.querySelectorAll('[data-course-row]'));
    const emptyState = document.querySelector('[data-course-search-empty]');
    const deleteDialog = document.getElementById('course-delete-modal');
    const confirmDelete = document.querySelector('[data-course-modal-confirm]');
    let pendingDeleteForm = null;

    const applyCourseSearch = () => {
        if (!search) return;
        const query = search.value.trim().toLocaleLowerCase();
        let visibleRows = 0;

        rows.forEach(row => {
            const source = (row.dataset.courseSearchText || row.textContent).toLocaleLowerCase();
            const matches = source.includes(query);
            row.hidden = !matches;
            if (matches) visibleRows += 1;
        });

        if (emptyState) emptyState.hidden = visibleRows > 0 || !query;
    };
    document.querySelector('[data-course-search-submit]')?.addEventListener('click', applyCourseSearch);
    search?.addEventListener('keydown', event => {
        if (event.key === 'Enter') {
            event.preventDefault();
            applyCourseSearch();
        }
    });

    rows.forEach(row => {
        const editButton = row.querySelector('[data-course-edit]');
        const updateForm = row.querySelector('[data-course-update-form]');
        if (!editButton || !updateForm) return;

        const fields = Array.from(row.querySelectorAll('[data-course-field]'));
        const editGroups = Array.from(row.querySelectorAll('[data-course-edit-group]'));
        const display = Array.from(row.querySelectorAll('[data-course-display]'));
        const saveButton = row.querySelector('[data-course-save]');
        const cancelButton = row.querySelector('[data-course-cancel]');
        const deleteForm = row.querySelector('[data-course-delete-form]');
        const disabledDeleteButton = row.querySelector('.course-delete-button.is-disabled');
        const originalValues = fields.map(field => (
            field.type === 'checkbox' ? field.checked : field.value
        ));

        const setEditing = editing => {
            if (editing) {
                const ojtField = row.querySelector('[data-course-exclusive="ojt"]');
                const labField = row.querySelector('[data-course-exclusive="lab"]');
                // Resolve legacy rows that may already have both flags set: keep OJT as the selected classification.
                if (ojtField?.checked && labField?.checked) labField.checked = false;
            }

            row.classList.toggle('is-editing', editing);
            fields.forEach(field => {
                field.hidden = !editing;
                field.disabled = !editing;
            });
            display.forEach(element => { element.hidden = editing; });
            editGroups.forEach(element => { element.hidden = !editing; });
            editButton.hidden = editing;
            if (saveButton) {
                saveButton.hidden = !editing;
                saveButton.disabled = !editing;
                saveButton.textContent = 'Save';
            }
            if (cancelButton) {
                cancelButton.hidden = !editing;
                cancelButton.disabled = !editing;
            }
            if (deleteForm) deleteForm.hidden = editing;
            if (disabledDeleteButton) disabledDeleteButton.hidden = editing;
            const deleteNote = row.querySelector('.course-delete-note');
            if (deleteNote) deleteNote.hidden = editing;
        };

        const synchronizePayload = () => {
            const payloadFields = new Map(
                Array.from(updateForm.querySelectorAll('[data-course-payload]')).map(field => [
                    field.dataset.coursePayload,
                    field
                ])
            );

            for (const field of fields) {
                const payload = payloadFields.get(field.dataset.courseField);
                if (!payload) {
                    console.error(`Missing course update payload: ${field.dataset.courseField}`);
                    return false;
                }

                payload.value = field.type === 'checkbox'
                    ? (field.checked ? '1' : '')
                    : field.value.trim();
            }

            return true;
        };

        editButton.addEventListener('click', () => {
            setEditing(true);
            fields.find(field => field.type !== 'checkbox')?.focus();
        });

        cancelButton?.addEventListener('click', () => {
            fields.forEach((field, index) => {
                if (field.type === 'checkbox') field.checked = originalValues[index];
                else field.value = originalValues[index];
            });
            setEditing(false);
            editButton.focus();
        });

        fields.filter(field => field.type !== 'checkbox').forEach(field => {
            field.addEventListener('keydown', event => {
                if (event.key === 'Enter' && row.classList.contains('is-editing')) {
                    event.preventDefault();
                    saveButton?.click();
                }
            });
        });

        row.addEventListener('keydown', event => {
            if (event.key === 'Escape' && row.classList.contains('is-editing')) {
                event.preventDefault();
                cancelButton?.click();
            }
        });

        updateForm.addEventListener('submit', event => {
            if (!row.classList.contains('is-editing')) {
                event.preventDefault();
                return;
            }

            const requiredFields = fields.filter(field => field.required);
            const invalidField = requiredFields.find(field => !field.value.trim());
            if (invalidField) {
                event.preventDefault();
                invalidField.reportValidity();
                invalidField.focus();
                return;
            }

            if (!synchronizePayload()) {
                event.preventDefault();
                return;
            }

            if (saveButton) {
                saveButton.disabled = true;
                saveButton.textContent = 'Saving…';
            }
            if (cancelButton) cancelButton.disabled = true;
        });

        setEditing(false);
    });

    const closeDeleteDialog = () => {
        if (deleteDialog?.open) deleteDialog.close();
        pendingDeleteForm = null;
    };

    document.querySelectorAll('[data-course-delete-form]').forEach(form => {
        form.addEventListener('submit', event => {
            if (!deleteDialog || typeof deleteDialog.showModal !== 'function') {
                if (!window.confirm('Delete this course? This action cannot be undone.')) event.preventDefault();
                return;
            }

            event.preventDefault();
            pendingDeleteForm = form;
            deleteDialog.showModal();
            document.querySelector('[data-course-modal-cancel]')?.focus();
        });
    });

    document.querySelector('[data-course-modal-cancel]')?.addEventListener('click', closeDeleteDialog);
    confirmDelete?.addEventListener('click', () => {
        if (!pendingDeleteForm) return;

        const submitButton = pendingDeleteForm.querySelector('button[type="submit"]');
        if (submitButton) {
            submitButton.disabled = true;
            submitButton.textContent = 'Deleting…';
        }

        // This intentionally bypasses the submit confirmation handler because
        // the user has already confirmed deletion in the dialog.
        pendingDeleteForm.submit();
    });

    deleteDialog?.addEventListener('click', event => {
        if (event.target === deleteDialog) closeDeleteDialog();
    });
    deleteDialog?.addEventListener('close', () => { pendingDeleteForm = null; });
});
