/* Admin/Staff shell: navigation, then realtime initialization. */
/* Extracted without changing parser execution order. */
(() => {
    document.addEventListener("click", function (event) {
        const toggle = event.target.closest(".user-management-nav .nav-toggle");

        if (!toggle) return;

        const navItem = toggle.closest(".user-management-nav");
        const isOpen = navItem.classList.toggle("is-open");

        toggle.setAttribute("aria-expanded", String(isOpen));
    });
})();

/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    (function () {
        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";

        const refreshableContainers = [
            "[data-live-container='requirements-table']",
            "[data-live-container='requirements-pagination']",
            "[data-live-container='faculty-submissions-table']",
            "[data-live-container='faculty-submissions-pagination']",
            "[data-live-container='faculty-overview-table']",
            "[data-live-container='faculty-overview-pagination']",
            "[data-live-panel]"
        ];

        let socket;
        let reconnectAttempt = 0;
        let refreshInProgress = false;
        let refreshTimer;

        function refreshCurrentPage() {
            if (
                refreshInProgress ||
                !refreshableContainers.some(function (selector) {
                    return document.querySelector(selector);
                })
            ) {
                return;
            }

            const activeElement = document.activeElement;

            if (
                activeElement &&
                activeElement.closest("[data-live-panel] form")
            ) {
                clearTimeout(refreshTimer);
                refreshTimer = setTimeout(refreshCurrentPage, 3000);
                return;
            }

            refreshInProgress = true;

            fetch(window.location.href, {
                headers: { "X-Requested-With": "XMLHttpRequest" },
                cache: "no-store"
            })
                .then(function (response) {
                    if (!response.ok) {
                        throw new Error("Realtime refresh failed.");
                    }

                    return response.text();
                })
                .then(function (html) {
                    const parsed = new DOMParser().parseFromString(html, "text/html");

                    refreshableContainers.forEach(function (selector) {
                        const current = document.querySelector(selector);
                        const updated = parsed.querySelector(selector);

                        if (current && updated) current.replaceWith(updated);
                    });

                    document.dispatchEvent(new CustomEvent("submissions-refreshed"));
                })
                .catch(function (error) {
                    console.error("Realtime page refresh failed:", error);
                })
                .finally(function () {
                    refreshInProgress = false;
                });
        }


        function connect() {
            socket = new WebSocket(`${protocol}//${window.location.host}/ws/realtime/`);

            socket.addEventListener("open", function () {
                reconnectAttempt = 0;
            });

            socket.addEventListener("message", function (event) {
                const message = JSON.parse(event.data);

                if (message.event === "submissions.update") {
                    if (window.location.pathname.includes("/documents/")) {
                        window.location.reload();
                        return;
                    }

                    refreshCurrentPage();
                }

                if (message.event === "management-dashboard.update") {
                    document.dispatchEvent(new CustomEvent("management-dashboard-update"));
                }

                if (message.event === "reviewer-dashboard.update") {
                    document.dispatchEvent(new CustomEvent("reviewer-dashboard-update"));
                }

                if (message.event === "security.activity-updated") {
                    document.dispatchEvent(new CustomEvent("security-activity-updated"));
                }

                if (message.event === "security.session-revoked") {
                    const notice = document.createElement("div");

                    notice.textContent = "This browser session was logged out from another browser.";

                    window.portalStyle(notice).cssText =
                        "position:fixed;top:20px;right:20px;z-index:9999;background:#7f1d1d;color:#fff;padding:12px 16px;border-radius:8px;font:13px sans-serif;";

                    document.body.appendChild(notice);

                    setTimeout(function () {
                        window.location.href = config.loginUrl;
                    }, 1200);
                }

                if (message.event === "notification.new") {
                    document.dispatchEvent(
                        new CustomEvent("notification-new", { detail: message.data })
                    );
                }
            });

            socket.addEventListener("close", function () {
                const delay = Math.min(30000, 1000 * (2 ** reconnectAttempt));

                reconnectAttempt += 1;
                setTimeout(connect, delay);
            });
        }


        connect();

        setInterval(function () {
            if (
                document.visibilityState === "visible" &&
                (!socket || socket.readyState !== WebSocket.OPEN)
            ) {
                refreshCurrentPage();
            }
        }, 30000);
    })();
})();
