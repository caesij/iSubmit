(() => {
    const params = new URLSearchParams(window.location.search);
    if (!params.has('imported') || !params.has('skipped') || !params.has('failed')) return;
    const dialog = document.getElementById('backup-import-summary');
    if (!dialog) return;
    document.getElementById('backup-imported-count').textContent = params.get('imported');
    document.getElementById('backup-skipped-count').textContent = params.get('skipped');
    document.getElementById('backup-failed-count').textContent = params.get('failed');
    dialog.querySelectorAll('[data-close-backup-summary]').forEach(button => button.addEventListener('click', () => dialog.close()));
    dialog.addEventListener('click', event => {
        if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener('close', () => {
        params.delete('imported'); params.delete('skipped'); params.delete('failed');
        const query = params.toString();
        window.history.replaceState({}, '', window.location.pathname + (query ? `?${query}` : '') + window.location.hash);
    });
    dialog.showModal();
})();
