/* Extracted without changing parser execution order. */
(() => {
    function togglePassword() {
        const input = document.getElementById('password');
        const button = document.getElementById('password_toggle_button');

        const isPassword = input.type === 'password';

        input.type = isPassword ? 'text' : 'password';

        button.classList.toggle('visible', isPassword);

        button.setAttribute(
            'aria-label',
            isPassword ? 'Hide password' : 'Show password'
        );

        button.setAttribute(
            'title',
            isPassword ? 'Hide password' : 'Show password'
        );
    }
    document.getElementById('password_toggle_button').addEventListener('click', togglePassword);
})();
