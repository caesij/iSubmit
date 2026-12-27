(() => {
    const params = new URLSearchParams(window.location.search);
    const requiredCounts = ['imported', 'skipped', 'failed'];

    if (!requiredCounts.every(name => params.has(name))) {
        return;
    }

    const dialog = document.getElementById('backup-import-summary');
    if (!dialog) {
        return;
    }

    document.getElementById('backup-imported-count').textContent = (
        params.get('imported')
    );
    document.getElementById('backup-recovered-count').textContent = (
        params.get('recovered') || '0'
    );
    document.getElementById('backup-skipped-count').textContent = (
        params.get('skipped')
    );
    document.getElementById('backup-failed-count').textContent = (
        params.get('failed')
    );

    dialog.querySelectorAll('[data-close-backup-summary]').forEach(button => {
        button.addEventListener('click', () => dialog.close());
    });

    dialog.addEventListener('click', event => {
        if (event.target === dialog) {
            dialog.close();
        }
    });

    dialog.addEventListener('close', () => {
        for (const name of [...requiredCounts, 'recovered']) {
            params.delete(name);
        }

        const query = params.toString();
        const nextUrl = (
            window.location.pathname
            + (query ? `?${query}` : '')
            + window.location.hash
        );
        window.history.replaceState({}, '', nextUrl);
    });

    dialog.showModal();
})();
