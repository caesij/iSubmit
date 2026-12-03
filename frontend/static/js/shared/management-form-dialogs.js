document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-open-dialog]').forEach(trigger => {
        const dialog = document.getElementById(trigger.dataset.openDialog);
        if (!dialog || typeof dialog.showModal !== 'function') return;

        const closeDialog = () => {
            if (dialog.open) dialog.close();
        };

        const openDialog = () => {
            if (!dialog.open) dialog.showModal();
            dialog.querySelector('[autofocus]')?.focus();
        };
        trigger.addEventListener('click', openDialog);

        dialog.querySelectorAll('[data-close-dialog]').forEach(button => {
            button.addEventListener('click', closeDialog);
        });

        dialog.addEventListener('click', event => {
            if (event.target === dialog) closeDialog();
        });

        dialog.addEventListener('close', () => trigger.focus());
        if (dialog.hasAttribute('data-reopen-dialog')) openDialog();
    });
});
