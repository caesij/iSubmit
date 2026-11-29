document.addEventListener('DOMContentLoaded', () => {
    // Keep lightweight create, rename, and delete forms in focused modal dialogs.
    document.querySelectorAll('[data-open-modal]').forEach(button => {
        button.addEventListener('click', () => {
            const dialog = document.getElementById(button.dataset.openModal);
            if (!dialog || typeof dialog.showModal !== 'function') return;

            dialog.showModal();
            dialog.querySelector('input:not([type="hidden"])')?.focus();
        });
    });

    document.querySelectorAll('[data-close-modal]').forEach(button => {
        button.addEventListener('click', () => button.closest('dialog')?.close());
    });

    document.querySelectorAll('.role-modal').forEach(dialog => {
        dialog.addEventListener('click', event => {
            if (event.target === dialog) dialog.close();
        });
    });

    document.querySelectorAll('[data-role-modal-form]').forEach(form => {
        form.addEventListener('submit', () => {
            const submitButton = form.querySelector('button[type="submit"]');
            if (!submitButton) return;

            submitButton.disabled = true;
            submitButton.textContent = submitButton.dataset.submittingLabel || 'Saving…';
        });
    });

    // Child permission checkboxes are only editable while their parent page is enabled.
    document.querySelectorAll('[data-page-toggle]').forEach(pageToggle => {
        const pageCard = pageToggle.closest('[data-permission-page]');
        if (!pageCard) return;

        const operations = pageCard.querySelectorAll('[data-page-operation]');
        const synchronizeOperations = () => {
            const pageEnabled = pageToggle.checked;

            operations.forEach(operation => {
                operation.disabled = !pageEnabled;
                if (!pageEnabled) operation.checked = false;
            });
        };

        pageToggle.addEventListener('change', synchronizeOperations);
        synchronizeOperations();
    });
});
