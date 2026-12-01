/* Extracted without changing parser execution order. */
(() => {
    document.querySelectorAll('[data-password-toggle]').forEach(function (button) {
        const input = document.getElementById(button.getAttribute('aria-controls'));
        const fieldLabel = document.querySelector('label[for="' + input.id + '"]').textContent.toLowerCase();

        button.addEventListener('click', function () {
            const showPassword = input.type === 'password';
            input.type = showPassword ? 'text' : 'password';
            button.classList.toggle('visible', showPassword);
            const action = (showPassword ? 'Hide ' : 'Show ') + fieldLabel;
            button.setAttribute('aria-label', action);
            button.setAttribute('title', action);
        });
    });
})();
