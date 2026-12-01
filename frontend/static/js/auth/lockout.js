/* Extracted without changing parser execution order. */
(() => {
    (function () {
      const timer = document.getElementById("cooldown-timer");

      if (!timer) return;

      let remaining = Number(timer.dataset.remainingSeconds);

      function formatTime(seconds) {
        const hours = Math.floor(seconds / 3600);
        const minutes = Math.floor((seconds % 3600) / 60);
        const secs = seconds % 60;

        return [hours, minutes, secs]
          .map((value) => String(value).padStart(2, "0"))
          .join(":");
      }

      function updateTimer() {
        timer.textContent = formatTime(remaining);
      }

      updateTimer();

      const interval = window.setInterval(function () {
        remaining = Math.max(0, remaining - 1);
        updateTimer();

        if (remaining === 0) {
          window.clearInterval(interval);

          const message = document.getElementById("cooldown-message");

          if (message) {
            message.textContent =
              "The cooldown has ended. You may try signing in again.";
          }
        }
      }, 1000);
    })();
})();
