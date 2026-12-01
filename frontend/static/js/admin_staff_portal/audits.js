/* Extracted without changing parser execution order. */
(() => {
    document.addEventListener('DOMContentLoaded', () => {
        const modal = document.getElementById('audit-purge-modal');
        const openButton = document.querySelector('[data-open-audit-purge]');
        const closeButtons = modal?.querySelectorAll('[data-close-audit-purge]') || [];
        const closeModal = () => {
            if (!modal) return;
            modal.hidden = true;
            document.body.classList.remove('audit-delete-open');
        };
        openButton?.addEventListener('click', () => {
            modal.hidden = false;
            document.body.classList.add('audit-delete-open');
        });
        closeButtons.forEach(button => button.addEventListener('click', closeModal));
        modal?.querySelector('[data-audit-purge-form]')?.addEventListener('submit', event => {
            const submitButton = event.currentTarget.querySelector('button[type="submit"]');
            if (submitButton) {
                submitButton.disabled = true;
                submitButton.textContent = 'Deleting...';
            }
        });
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && modal && !modal.hidden) closeModal();
        });
    });
})();
