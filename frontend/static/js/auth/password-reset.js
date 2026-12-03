/* Password reset visibility toggles: crossed eye means concealed password. */
(() => {
    document.querySelectorAll('[data-password-toggle]').forEach(function (button) {
        const input = document.getElementById(button.getAttribute('aria-controls'));
        if (!input) return;

        const label = document.querySelector('label[for="' + input.id + '"]');
        const fieldLabel = label ? label.textContent.trim().toLowerCase() : 'password';

        const syncToggleState = function () {
            const showing = input.type === 'text';
            button.classList.toggle('is-hidden', !showing);
            const action = (showing ? 'Hide ' : 'Show ') + fieldLabel;
            button.setAttribute('aria-label', action);
            button.setAttribute('title', action);
            button.setAttribute('aria-pressed', String(showing));
        };

        syncToggleState();
        button.addEventListener('click', function () {
            input.type = input.type === 'password' ? 'text' : 'password';
            syncToggleState();
        });
    });
})();
