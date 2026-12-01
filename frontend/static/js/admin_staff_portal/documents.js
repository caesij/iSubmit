/* Extracted without changing parser execution order. */
(() => {
    (() => {
        const form = document.querySelector('[data-document-form]');
        if (!form) return;
        const all = form.querySelector('[data-select-all]');
        const selected = form.querySelectorAll('[data-document-select]');
        const count = form.querySelector('[data-selected-count]');
        const update = () => { count.textContent = form.querySelectorAll('[data-document-select]:checked').length; };
        all?.addEventListener('change', () => {
            selected.forEach((checkbox) => { checkbox.checked = all.checked; });
            update();
        });
        selected.forEach((checkbox) => checkbox.addEventListener('change', update));
        form.addEventListener('submit', (event) => {
            if (event.submitter?.dataset.confirm && !window.confirm(event.submitter.dataset.confirm)) event.preventDefault();
        });
    })();
})();
