/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    document.addEventListener("DOMContentLoaded", function () {
        const bell = document.getElementById("notif-bell");
        const badge = document.getElementById("notif-badge");
        const dropdown = document.getElementById("notif-dropdown");
        const listContainer =
            document.getElementById("notification-list-container");

        if (!bell || !badge || !dropdown) {
            return;
        }

        let dropdownLoading = false;
        let listLoading = false;

        function updateBadge(count) {
            const unreadCount = config.normalizeCount === 'true'
                ? Math.max(0, Number(count) || 0)
                : count;

            badge.textContent = unreadCount;
            window.portalStyle(badge).display =
                unreadCount > 0 ? "flex" : "none";
        }

        async function loadNotificationDropdown() {
            if (dropdownLoading) {
                return;
            }

            dropdownLoading = true;

            try {
                const response = await fetch(
                    config.dropdownUrl,
                    {
                        method: "GET",
                        cache: "no-store",
                        headers: {
                            "X-Requested-With": "XMLHttpRequest"
                        }
                    }
                );

                if (!response.ok) {
                    throw new Error(
                        "We couldn't load your notifications."
                    );
                }

                const data = await response.json();

                dropdown.innerHTML = data.html;
                updateBadge(data.unread_count);
            } catch (error) {
                console.error(
                    "Notification dropdown failed:",
                    error
                );

                dropdown.innerHTML = `
                    <div class="notif-dropdown-empty">
                        We couldn't load your notifications. Please try again.
                    </div>
                `;
            } finally {
                dropdownLoading = false;
            }
        }

        async function loadNotificationList() {
            if (!listContainer || listLoading) {
                return;
            }

            listLoading = true;

            try {
                const response = await fetch(
                    config.listDataUrl +
                    window.location.search,
                    {
                        method: "GET",
                        cache: "no-store",
                        headers: {
                            "X-Requested-With": "XMLHttpRequest"
                        }
                    }
                );

                if (!response.ok) {
                    throw new Error(
                        "We couldn't refresh your notifications."
                    );
                }

                const data = await response.json();

                listContainer.innerHTML = data.html;
            } catch (error) {
                console.error(
                    "Notification list refresh failed:",
                    error
                );
            } finally {
                listLoading = false;
            }
        }

        bell.addEventListener("click", function (event) {
            event.stopPropagation();

            const isOpen =
                getComputedStyle(dropdown).display === "block";

            if (isOpen) {
                window.portalStyle(dropdown).display = "none";
                bell.setAttribute(
                    "aria-expanded",
                    "false"
                );
                return;
            }

            window.portalStyle(dropdown).display = "block";
            bell.setAttribute(
                "aria-expanded",
                "true"
            );

            dropdown.innerHTML = `
                <div class="notif-dropdown-empty">
                    Loading notifications...
                </div>
            `;

            loadNotificationDropdown();
        });

        document.addEventListener("click", function (event) {
            if (!event.target.closest(".notification-wrap")) {
                window.portalStyle(dropdown).display = "none";
                bell.setAttribute(
                    "aria-expanded",
                    "false"
                );
            }
        });

        document.addEventListener(
            "notification-new",
            function () {
                loadNotificationDropdown();
                loadNotificationList();
            }
        );

        document.addEventListener(
            "notification-read",
            function (event) {
                if (event.detail && event.detail.unread_count !== undefined) {
                    updateBadge(event.detail.unread_count);
                }
                loadNotificationDropdown();
                loadNotificationList();
            }
        );

        loadNotificationDropdown();
    });
})();
