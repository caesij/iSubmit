(() => {
    document.addEventListener("DOMContentLoaded", () => {
        const dialog = document.getElementById("notification-view-dialog");
        const title = document.getElementById("notification-view-title");
        const type = document.getElementById("notification-view-type");
        const date = document.getElementById("notification-view-date");
        const message = document.getElementById("notification-view-message");
        const link = document.getElementById("notification-view-link");

        if (!dialog || typeof dialog.showModal !== "function") {
            return;
        }

        let activeNotificationId = null;

        function setDialogContent(trigger) {
            title.textContent = trigger.dataset.title || "Notification";
            type.textContent = trigger.dataset.type || "";
            date.textContent = trigger.dataset.createdAt || "";
            message.textContent = trigger.dataset.message || "";

            const destination = trigger.dataset.link || "";
            link.hidden = true;
            link.removeAttribute("href");

            if (destination) {
                try {
                    const target = new URL(destination, window.location.origin);
                    if (target.origin === window.location.origin) {
                        link.href = target.href;
                        link.hidden = false;
                    }
                } catch (error) {
                    console.warn("Notification destination is invalid.", error);
                }
            }

            activeNotificationId = trigger.dataset.notificationId || null;
        }

        async function markNotificationRead(trigger) {
            const card = trigger.closest(".notification-card");
            if (!card || !card.classList.contains("unread")) {
                return null;
            }

            const form = card.querySelector(".notification-mark-read-form");
            if (!form) {
                throw new Error("The notification could not be marked as read.");
            }

            trigger.disabled = true;
            trigger.setAttribute("aria-busy", "true");

            try {
                const response = await fetch(form.action, {
                    method: "POST",
                    body: new FormData(form),
                    credentials: "same-origin",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "application/json"
                    }
                });

                const data = await response.json();
                if (!response.ok || !data.success || !data.is_read) {
                    throw new Error("We couldn't mark this notification as read. Please try again.");
                }

                card.classList.remove("unread");
                form.remove();

                document.dispatchEvent(new CustomEvent("notification-read", {
                    detail: { unread_count: data.unread_count }
                }));

                return data;
            } finally {
                trigger.disabled = false;
                trigger.removeAttribute("aria-busy");
            }
        }

        function openDialog(trigger) {
            setDialogContent(trigger);
            dialog.showModal();
            dialog.querySelector("[data-close-notification-dialog]")?.focus();
        }

        document.addEventListener("click", async event => {
            const trigger = event.target.closest("[data-open-notification]");
            if (!trigger) {
                return;
            }

            event.preventDefault();

            try {
                await markNotificationRead(trigger);
                openDialog(trigger);
            } catch (error) {
                console.error("Notification could not be opened.", error);
                const card = trigger.closest(".notification-card");
                let status = card?.querySelector(".notification-view-error");

                if (card && !status) {
                    status = document.createElement("p");
                    status.className = "notification-view-error";
                    status.setAttribute("role", "alert");
                    card.append(status);
                }

                if (status) {
                    status.textContent = error.message || "Unable to open this notification. Please try again.";
                }
            }
        });

        dialog.querySelectorAll("[data-close-notification-dialog]").forEach(button => {
            button.addEventListener("click", () => dialog.close());
        });

        dialog.addEventListener("click", event => {
            if (event.target === dialog) {
                dialog.close();
            }
        });

        dialog.addEventListener("close", () => {
            const trigger = activeNotificationId
                ? Array.from(document.querySelectorAll("[data-open-notification]")).find(
                    item => item.dataset.notificationId === activeNotificationId
                )
                : null;
            trigger?.focus();
            activeNotificationId = null;
        });
    });
})();
