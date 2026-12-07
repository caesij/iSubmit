/* Capture preserves the former target handlers' order before bubble listeners.
   Delegation also preserves controls in fetched fragments. */
document.addEventListener('change', event => {
    const input = event.target;
    if (!input.matches('[data-auto-upload]')) return;

    const uploadArea = input.closest('[data-max-upload-bytes]');
    const limit = Number(uploadArea?.dataset.maxUploadBytes);
    if (limit > 0 && Array.from(input.files).some(file => file.size > limit)) {
        input.value = '';
        window.showPortalMessage(uploadArea.dataset.uploadSizeErrorMessage, 'error');
        event.stopImmediatePropagation();
        return;
    }
    input.form.requestSubmit();
}, true);
document.addEventListener('click', event => {
    const dismiss = event.target.closest('[data-dismiss-banner]');
    if (dismiss) window.portalStyle(dismiss.closest('.banner')).display = 'none';
    if (event.target.closest('[data-print-report]')) window.print();
}, true);
document.addEventListener('submit', event => {
    if (event.target.matches('[data-confirm-access-reset]') && !window.confirm('Clear this access attempt record and any matching account lockout?')) event.preventDefault();
}, true);
