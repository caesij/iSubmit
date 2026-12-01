/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    const departmentComplianceInitialData = document.getElementById("department-compliance-initial-data");
    if (departmentComplianceInitialData && typeof updateDepartmentComplianceChart === "function") {
        try {
            updateDepartmentComplianceChart({
                compliance_by_department: JSON.parse(departmentComplianceInitialData.textContent || "[]")
            });
        } catch (error) {
            console.error("Initial department compliance chart data could not be rendered:", error);
        }
    }

    let selectedDocumentsStatus = "";

    async function refreshStaffDashboard() {
        try {
            const response = await fetch(
                config.reviewerDashboardDataUrl,
                {
                    method: "GET",
                    credentials: "same-origin",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest"
                    }
                }
            );

            if (!response.ok) {
                return;
            }

            const data = await response.json();

            updateStats(data);
            updateReviewProgress(data);
            updateSubmissionTrends(data);
            updateDocumentsOverview(data);
            updateDepartmentComplianceChart(data);

        } catch (error) {
            console.error(
                "Staff dashboard update failed:",
                error
            );
        }
    }

    function updateStats(data) {
        const stats = {
            "stat-faculty": data.faculty_count,
            "stat-completed-reviews": data.completed_reviews_count,
            "stat-submitted": data.submitted_count,
            "stat-under-review": data.under_review_count,
            "stat-returned": data.returned_count
        };

        Object.entries(stats).forEach(([id, value]) => {
            const element = document.getElementById(id);

            if (element) {
                element.textContent = value;
            }
        });
    }

    function updateReviewProgress(data) {
        const value = document.getElementById("compliance-value");

        const circle = document.querySelector(".compliance-circle");

        const reviewedDetails = document.getElementById("reviewed-details");

        const pendingDetails = document.getElementById("pending-details");

        const reviewedPercentage = Math.max(
            0,
            Math.min(
                100,
                Number(data.review_progress) || 0
            )
        );

        const pendingPercentage = Math.max(
            0,
            Math.min(
                100,
                Number(data.pending_review_progress) || 0
            )
        );

        const completedCount =
            Number(data.completed_reviews_count) || 0;

        const pendingCount =
            Number(data.pending_review_count) || 0;

        if (value) {
            value.textContent = `${reviewedPercentage}%`;
        }

        if (circle) {
            window.portalStyle(circle).setProperty(
                "--reviewed",
                `${reviewedPercentage}%`
            );

            window.portalStyle(circle).setProperty(
                "--pending",
                `${pendingPercentage}%`
            );
        }

        if (reviewedDetails) {
            reviewedDetails.textContent =
                `${reviewedPercentage}% (${completedCount})`;
        }

        if (pendingDetails) {
            pendingDetails.textContent =
                `${pendingPercentage}% (${pendingCount})`;
        }
    }

    function updateDocumentsOverview(data) {
        const body = document.getElementById("documents-overview-body");

        if (!body) {
            return;
        }

        body.innerHTML = "";

        if (
            !data.documents_overview ||
            data.documents_overview.length === 0
        ) {
            body.innerHTML = `
                <tr>
                    <td colspan="5" class="empty-row">
                        No documents found.
                    </td>
                </tr>
            `;

            return;
        }

        data.documents_overview.forEach(submission => {
            const row = document.createElement("tr");

            row.dataset.status = submission.status;

            row.innerHTML = `
                <td>${submission.faculty}</td>
                <td>
                    <span class="faculty-type-badge">
                        ${submission.faculty_type}
                    </span>
                </td>
                <td>${submission.bin_title} ${submission.is_late ? '<span class="document-late-badge">Late</span>' : ''}</td>
                <td>${submission.latest_submission_date}</td>
                <td>
                    <a href="${submission.faculty_bins_url}" class="view-bins-link">
                        View Bins
                        <img src="${config.arrowRightIcon}" alt="">
                    </a>
                </td>
            `;

            body.appendChild(row);
        });

        applyDocumentsOverviewFilter();
    }

    function applyDocumentsOverviewFilter() {
        document.querySelectorAll(
            "#documents-overview-body tr[data-status]"
        ).forEach(row => {
            const matchesStatus =
                !selectedDocumentsStatus ||
                row.dataset.status === selectedDocumentsStatus ||
                (
                    selectedDocumentsStatus === "SUBMITTED" &&
                    row.dataset.status === "RESUBMITTED"
                );

            window.portalStyle(row).display = matchesStatus ? "" : "none";
        });
    }

    function updateSubmissionTrends(data) {
        const svg = document.getElementById("trend-line");

        if (!svg || !data.submission_trends) {
            return;
        }

        svg.innerHTML = "";

        const values = data.submission_trends.map(
            item => Number(item.count) || 0
        );

        if (!values.length) {
            return;
        }

        const width = 500;
        const height = 200;
        const padding = 20;

        const max = Math.max(...values, 1);

        const step = values.length > 1
            ? (width - padding * 2) / (values.length - 1)
            : 0;

        const points = values.map((value, index) => {
            const x = padding + index * step;

            const y =
                height -
                padding -
                (value / max) *
                (height - padding * 2);

            return `${x},${y}`;
        }).join(" ");

        const polyline = document.createElementNS(
            "http://www.w3.org/2000/svg",
            "polyline"
        );

        polyline.setAttribute("points", points);

        svg.appendChild(polyline);

        values.forEach((value, index) => {
            const x = padding + index * step;

            const y =
                height -
                padding -
                (value / max) *
                (height - padding * 2);

            const circle = document.createElementNS(
                "http://www.w3.org/2000/svg",
                "circle"
            );

            circle.setAttribute("cx", x);
            circle.setAttribute("cy", y);
            circle.setAttribute("r", 4);

            svg.appendChild(circle);
        });
    }

    document.addEventListener(
        "reviewer-dashboard-update",
        refreshStaffDashboard
    );

    document.querySelectorAll(".document-tab").forEach(tab => {
        tab.addEventListener("click", function () {
            selectedDocumentsStatus = this.dataset.status;

            document.querySelectorAll(".document-tab").forEach(item => {
                item.classList.toggle("active", item === this);
            });

            applyDocumentsOverviewFilter();
        });
    });

    refreshStaffDashboard();
})();
