/* Capture preserves the former target handlers' order before bubble listeners.
   Delegation also preserves controls in fetched fragments. */
document.addEventListener('change', event => {
    const input = event.target;
    if (!input.matches('[data-auto-upload]')) return;

    const limit = Number(input.closest('[data-max-upload-bytes]')?.dataset.maxUploadBytes);
    input.form.querySelector('.upload-size-error')?.remove();
    if (limit > 0 && Array.from(input.files).some(file => file.size > limit)) {
        input.value = '';
        const error = document.createElement('p');
        error.className = 'upload-size-error';
        error.setAttribute('role', 'alert');
        error.textContent = 'This file exceeds the 10 MB limit. Choose a smaller file.';
        input.form.append(error);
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
