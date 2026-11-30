document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-open-dialog]').forEach(trigger => {
        const dialog = document.getElementById(trigger.dataset.openDialog);
        if (!dialog || typeof dialog.showModal !== 'function') return;

        const closeDialog = () => {
            if (dialog.open) dialog.close();
        };

        trigger.addEventListener('click', () => {
            dialog.showModal();
            dialog.querySelector('[autofocus]')?.focus();
        });

        dialog.querySelectorAll('[data-close-dialog]').forEach(button => {
            button.addEventListener('click', closeDialog);
        });

        dialog.addEventListener('click', event => {
            if (event.target === dialog) closeDialog();
        });

        dialog.addEventListener('close', () => trigger.focus());
    });
});
