document.addEventListener('DOMContentLoaded', () => {
    const toggle = document.querySelector('.document-backup-toggle');
    const dialog = document.getElementById('system-backup-dialog');
    if (!toggle || !dialog) return;

    toggle.addEventListener('click', () => dialog.showModal());
    dialog.querySelector('.document-backup-close')?.addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', (event) => {
        if (event.target === dialog) dialog.close();
    });
});
