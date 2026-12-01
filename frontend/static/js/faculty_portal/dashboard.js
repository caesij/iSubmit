/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    let selectedOverviewTab = config.selectedTab;

    async function refreshFacultyDashboard(overviewOnly = false) {
        try {
            const dataUrl = new URL(
                config.dashboardDataUrl,
                window.location.origin
            );

            dataUrl.searchParams.set("tab", selectedOverviewTab);

            if (overviewOnly) {
                dataUrl.searchParams.set("overview_only", "1");
            }

            const response = await fetch(dataUrl.toString(), {
                method: "GET",
                credentials: "same-origin",
                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                }
            });

            if (!response.ok) {
                console.error("Failed to fetch dashboard data.");
                return;
            }

            const data = await response.json();

            /* ---------- Submission overview ---------- */
            const overviewContainer = document.getElementById(
                "submission-overview-list"
            );

            if (overviewContainer) {
                overviewContainer.innerHTML = "";

                if (
                    !data.overview_submissions ||
                    data.overview_submissions.length === 0
                ) {
                    overviewContainer.innerHTML = `
                        <div data-static-style="overview-empty-state">
                            No submissions yet.
                        </div>
                    `;
                } else {
                    data.overview_submissions.forEach(function (sub) {
                        const row = document.createElement("div");
                        row.className = "overview-row";

                        let statusHtml = "";

                        if (sub.status === "APPROVED") {
                            statusHtml =
                                `<span class="pill pill-approved">Approved</span>`;
                        } else if (
                            sub.status === "SUBMITTED" ||
                            sub.status === "RESUBMITTED"
                        ) {
                            statusHtml =
                                `<span class="pill pill-submitted">Submitted</span>`;
                        } else if (sub.status === "UNDER_REVIEW") {
                            statusHtml =
                                `<span class="pill pill-under-review">Under Review</span>`;
                        } else if (sub.status === "PENDING_APPROVAL") {
                            statusHtml =
                                `<span class="pill pill-pending-approval">Pending Approval</span>`;
                        } else if (sub.status === "NEEDS_REVISION") {
                            statusHtml =
                                `<span class="pill pill-returned">Returned</span>`;
                        }

                        row.innerHTML = `
                            <div class="overview-file">
                                <img
                                    src="${config.submissionOverviewDocumentsIcon}"
                                    alt=""
                                    class="overview-icon"
                                >
                                <div>
                                    <div class="overview-name">${sub.title} ${sub.is_late ? '<span class="document-late-badge">Late</span>' : ''}</div>
                                    <div class="overview-when">${sub.date} • ${sub.time}</div>
                                </div>
                            </div>
                            ${statusHtml}
                        `;

                        overviewContainer.appendChild(row);
                    });
                }
            }

            if (overviewOnly) return;

            /* ---------- Statistics ---------- */
            function setStat(id, value) {
                const element = document.getElementById(id);

                if (!element) return;

                if (element.textContent !== String(value)) {
                    element.textContent = value;

                    const card = element.parentElement;
                    card.classList.remove("stat-flash");
                    void card.offsetWidth;
                    card.classList.add("stat-flash");
                }
            }

            setStat("stat-total", data.total_requirements);
            setStat("stat-approved", data.approved_count);
            setStat("stat-submitted", data.total_submitted_count);
            setStat("stat-under-review", data.under_review_count);
            setStat("stat-pending-approval", data.pending_approval_count);
            setStat("stat-returned", data.returned_count);

            /* ---------- Progress bar ---------- */
            const segments = {
                "seg-approved": data.approved_pct,
                "seg-submitted": data.submitted_pct,
                "seg-under-review": data.under_review_pct,
                "seg-pending-approval": data.pending_approval_pct,
                "seg-returned": data.returned_pct
            };

            Object.entries(segments).forEach(function ([id, percentage]) {
                const element = document.getElementById(id);

                if (!element) {
                    console.warn(`Progress bar segment not found: ${id}`);
                    return;
                }

                window.portalStyle(element).width = `${Number(percentage) || 0}%`;
            });


            /* ---------- Upcoming deadlines ---------- */
            const deadlineContainer = document.getElementById(
                "upcoming-deadlines"
            );

            if (deadlineContainer) {
                deadlineContainer.innerHTML = "";

                if (
                    !data.upcoming_deadlines ||
                    data.upcoming_deadlines.length === 0
                ) {
                    deadlineContainer.innerHTML = `
                        <div
                            class="no-upcoming-deadlines"
                            data-static-style="deadline-empty-state"
                        >
                            No upcoming deadlines.
                        </div>
                    `;
                } else {
                    data.upcoming_deadlines.forEach(function (req) {
                        const row = document.createElement("div");
                        row.className = "deadline-row";

                        const icon = document.createElement("img");
                        icon.className = "deadline-icon";
                        icon.src =
                            config.upcomingDeadlineDocumentsIcon;
                        icon.alt = "";

                        const title = document.createElement("div");
                        title.className = "deadline-title";
                        title.textContent = `${req.requirement_title} (${req.left})`;

                        const date = document.createElement("div");
                        date.className = "deadline-date";
                        date.textContent = req.deadline;

                        row.appendChild(icon);
                        row.appendChild(title);
                        row.appendChild(date);

                        deadlineContainer.appendChild(row);
                    });
                }
            }
        } catch (error) {
            console.error(
                "Dashboard realtime update failed:",
                error
            );
        }
    }

    /* ---------- Tab filtering without page reload ---------- */
    document.querySelectorAll(".overview-tab").forEach(function (tab) {
        tab.addEventListener("click", function (event) {
            event.preventDefault();

            selectedOverviewTab = this.dataset.tab || "all";

            document.querySelectorAll(".overview-tab").forEach(function (item) {
                item.classList.remove("active");
            });

            this.classList.add("active");

            const currentUrl = new URL(window.location.href);
            currentUrl.searchParams.set("tab", selectedOverviewTab);
            window.history.replaceState({}, "", currentUrl);

            refreshFacultyDashboard(true);
        });
    });

    /* ---------- Realtime dashboard updates ---------- */
    document.addEventListener("dashboard-update", () => {
        refreshFacultyDashboard(false);
    });
})();
