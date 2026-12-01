/* Extracted without changing parser execution order. */
(() => {
    (() => {
        const all = document.getElementById('select-all-requirements');
        const table = document.querySelector('.period-requirements-card');
        const boxes = () => [...table.querySelectorAll('.requirement-select')];
        all.addEventListener('change', () => boxes().forEach(box => { box.checked = all.checked; }));
        table.addEventListener('change', event => {
            if (!event.target.matches('.requirement-select')) return;
            const selected = boxes().filter(box => box.checked).length;
            all.checked = boxes().length > 0 && selected === boxes().length;
            all.indeterminate = selected > 0 && !all.checked;
        });
    })();
})();
