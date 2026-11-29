document.addEventListener('DOMContentLoaded', () => {
    const dismissToast = toast => {
        if (!toast || toast.dataset.dismissing === 'true') return;
        toast.dataset.dismissing = 'true';
        toast.classList.add('is-dismissing');
        window.setTimeout(() => toast.remove(), 220);
    };

    document.querySelectorAll('[data-portal-toast]').forEach(toast => {
        toast.querySelector('[data-dismiss-toast]')?.addEventListener('click', () => dismissToast(toast));
        window.setTimeout(() => dismissToast(toast), 5200);
    });
});
