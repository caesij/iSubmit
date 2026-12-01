/* Extracted without changing parser execution order. */
(() => {
    document.querySelectorAll('.password-toggle').forEach(function (toggle) {
        toggle.addEventListener('click', function () {
            const input = toggle.parentElement.querySelector('input');
            const showing = input.type === 'text';
            input.type = showing ? 'password' : 'text';
            toggle.setAttribute('aria-pressed', String(!showing));
            toggle.setAttribute('aria-label', (showing ? 'Show' : 'Hide') + ' password');
        });
    });

    function bindSessionSelection() {
        const form = document.getElementById('session-selection-form');
        const button = document.getElementById('logout-selected');
        if (!form || !button) return;
        const checkboxes = Array.from(document.querySelectorAll('.session-checkbox:not(:disabled)'));
        checkboxes.forEach(function (checkbox) {
            checkbox.onchange = function () {
                form.querySelectorAll('input[name="record_ids"]').forEach(function (input) {
                    input.remove();
                });
                checkboxes.filter(function (item) { return item.checked; }).forEach(function (item) {
                    const input = document.createElement('input');
                    input.type = 'hidden';
                    input.name = 'record_ids';
                    input.value = item.value;
                    form.appendChild(input);
                });
                button.disabled = !checkboxes.some(function (item) { return item.checked; });
            };
        });
    }

    bindSessionSelection();
    document.addEventListener('security-activity-updated', function () {
        window.location.reload();
    });
})();
