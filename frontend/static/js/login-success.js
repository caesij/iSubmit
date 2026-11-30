(() => {
    const countdown = document.getElementById('success-countdown');
    const continueLink = document.getElementById('success-continue');
    if (!countdown || !continueLink) return;

    const deadline = Date.now() + 5000;
    const timer = window.setInterval(() => {
        const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
        countdown.textContent = `${seconds} ${seconds === 1 ? 'second' : 'seconds'}`;
        if (seconds === 0) {
            window.clearInterval(timer);
            window.location.replace(continueLink.href);
        }
    }, 250);
})();
