/* Password visibility toggle: crossed eye when hidden, plain eye when visible. */
(() => {
    const input = document.getElementById('password');
    const button = document.getElementById('password_toggle_button');
    if (!input || !button) return;

    // Keep the initial icon synchronized with the actual input type.
    button.classList.toggle('is-hidden', input.type === 'password');
    button.setAttribute('aria-pressed', String(input.type === 'text'));

    button.addEventListener('click', function () {
        const showPassword = input.type === 'password';
        input.type = showPassword ? 'text' : 'password';

        // A strike-through means the password is currently concealed.
        button.classList.toggle('is-hidden', !showPassword);
        button.setAttribute('aria-pressed', String(showPassword));

        const action = showPassword ? 'Hide password' : 'Show password';
        button.setAttribute('aria-label', action);
        button.setAttribute('title', action);
    });
})();
