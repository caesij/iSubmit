/* Shared delegated actions used across portal pages. */
document.addEventListener('click', event => {
    const dismiss = event.target.closest('[data-dismiss-banner]');
    if (dismiss) window.portalStyle(dismiss.closest('.banner')).display = 'none';
    if (event.target.closest('[data-print-report]')) window.print();
}, true);
document.addEventListener('submit', event => {
    if (event.target.matches('[data-confirm-access-reset]') && !window.confirm('Clear this access attempt record and any matching account lockout?')) event.preventDefault();
}, true);
