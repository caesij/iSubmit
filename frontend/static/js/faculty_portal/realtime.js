/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    (function () {
        const protocol =
            window.location.protocol === "https:"
                ? "wss:"
                : "ws:";

        const socket = new WebSocket(
            `${protocol}//${window.location.host}/ws/realtime/`
        );

        socket.addEventListener("open", function () {
            console.log("Realtime connected");
        });

        socket.addEventListener("message", function (event) {
            const message = JSON.parse(event.data);

            if (message.event === "management-dashboard.update") {
                document.dispatchEvent(
                    new CustomEvent("management-dashboard-update")
                );
            }

            if (message.event === "reviewer-dashboard.update") {
                document.dispatchEvent(
                    new CustomEvent("reviewer-dashboard-update")
                );
            }

            if (message.event === "dashboard.update") {
                document.dispatchEvent(
                    new CustomEvent("dashboard-update")
                );
            }

            if (message.event === "submission_bin.update") {
                document.dispatchEvent(
                    new CustomEvent("submission-bin-update")
                );
            }

            if (message.event === "my-submissions.update") {
                document.dispatchEvent(
                    new CustomEvent("my-submissions-update")
                );
            }
            if (message.event === "documents.update") {
                document.dispatchEvent(
                    new CustomEvent("documents-update", {detail: message.data})
                );
                if (window.location.pathname.includes("/my_documents/")) {
                    if (window.location.pathname.includes("/view/")) {
                        window.location.href = config.allDocumentsUrl;
                    } else {
                        window.location.reload();
                    }
                }
                if (window.location.pathname.includes("/my_submissions/submissions/view/")) {
                    window.location.href = config.mySubmissionsUrl;
                }
                document.dispatchEvent(new CustomEvent("my-submissions-update"));
            }
            if (message.event === "security.activity-updated") {
                document.dispatchEvent(new CustomEvent("security-activity-updated"));
            }
            if (message.event === "security.session-revoked") {
                const notice = document.createElement("div");
                notice.textContent = "This browser session was logged out from another browser.";
                window.portalStyle(notice).cssText = "position:fixed;top:20px;right:20px;z-index:9999;background:#7f1d1d;color:#fff;padding:12px 16px;border-radius:8px;font:13px sans-serif;";
                document.body.appendChild(notice);
                setTimeout(function () {
                    window.location.href = config.loginUrl;
                }, 1200);
            }

            if (message.event === "notification.new") {
                document.dispatchEvent(
                    new CustomEvent("notification-new", {
                        detail: message.data
                    })
                );
            }
        });

        socket.addEventListener("close", function () {
            console.log("Realtime disconnected");
        });

        socket.addEventListener("error", function (error) {
            console.error(
                "Realtime WebSocket error:",
                error
            );
        });
    })();
})();
