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

    async function refreshAdminDashboard() {
        try {
            const response = await fetch(
                config.managementDashboardDataUrl,
                {
                    method: "GET",
                    credentials: "same-origin",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest"
                    }
                }
            );

            if (!response.ok) return;

            const data = await response.json();

            updateStats(data);
            updateCompliance(data);
            updateDocumentsOverview(data);
            updateSubmissionTrends(data);
            updateDepartmentComplianceChart(data);

        } catch (error) {
            console.error("Admin dashboard update failed:", error);
        }
    }

    function updateStats(data) {
        const stats = {
            "stat-faculty": data.faculty_count,
            "stat-approved": data.approved_count,
            "stat-submitted": data.submitted_count,
            "stat-pending-approval": data.pending_approval_count,
            "stat-requirements": data.active_requirement_count
        };

        Object.entries(stats).forEach(([id, value]) => {
            const element = document.getElementById(id);

            if (element) {
                element.textContent = value;
            }
        });
    }

    function updateCompliance(data) {
        const value = document.getElementById("compliance-value");
        const circle = document.querySelector(".compliance-circle");

        const fullyCompliantDetails = document.getElementById("fully-compliant-details");
        const inProgressDetails = document.getElementById("in-progress-details");
        const notSubmittedDetails = document.getElementById("not-submitted-details");

        const fullyCompliantPercentage =
            Math.max(0, Math.min(100, Number(data.fully_compliant_percentage) || 0));

        const inProgressPercentage =
            Math.max(0, Math.min(100, Number(data.in_progress_percentage) || 0));

        const notSubmittedPercentage =
            Math.max(0, Math.min(100, Number(data.not_submitted_percentage) || 0));

        const fullyCompliantCount = Number(data.fully_compliant_count) || 0;
        const inProgressCount = Number(data.in_progress_count) || 0;
        const notSubmittedCount = Number(data.not_submitted_count) || 0;

        if (value) {
            value.textContent = `${fullyCompliantPercentage}%`;
        }

        if (circle) {
            const firstEnd = fullyCompliantPercentage;
            const secondEnd = fullyCompliantPercentage + inProgressPercentage;

            window.portalStyle(circle).background = `
                conic-gradient(
                    #991b1b 0% ${firstEnd}%,
                    #e6e600 ${firstEnd}% ${secondEnd}%,
                    #bdbdbd ${secondEnd}% 100%
                )
            `;
        }

        if (fullyCompliantDetails) {
            fullyCompliantDetails.textContent =
                `${fullyCompliantPercentage}% (${fullyCompliantCount})`;
        }

        if (inProgressDetails) {
            inProgressDetails.textContent =
                `${inProgressPercentage}% (${inProgressCount})`;
        }

        if (notSubmittedDetails) {
            notSubmittedDetails.textContent =
                `${notSubmittedPercentage}% (${notSubmittedCount})`;
        }
    }

    function updateDocumentsOverview(data) {
        const body = document.getElementById("documents-overview-body");

        if (!body) return;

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

    function updateSubmissionTrends(data) {
        const svg = document.getElementById("trend-line");

        if (!svg || !data.submission_trends) return;

        svg.innerHTML = "";

        const values = data.submission_trends.map(
            item => Number(item.count) || 0
        );

        if (!values.length) return;

        const width = 500;
        const height = 200;
        const padding = 20;

        const max = Math.max(...values, 1);

        const step = values.length > 1
            ? (width - padding * 2) / (values.length - 1)
            : 0;

        const points = values.map((value, index) => {
            const x = padding + index * step;
            const y = height - padding - (value / max) * (height - padding * 2);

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
            const y = height - padding - (value / max) * (height - padding * 2);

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

    function applyDocumentsOverviewFilter() {
        const rows = document.querySelectorAll(
            "#documents-overview-body tr[data-status]"
        );

        rows.forEach(row => {
            const status = row.dataset.status;

            const matchesStatus =
                !selectedDocumentsStatus ||
                status === selectedDocumentsStatus ||
                (
                    selectedDocumentsStatus === "SUBMITTED" &&
                    status === "RESUBMITTED"
                );

            window.portalStyle(row).display = matchesStatus ? "" : "none";
        });
    }

    document.querySelectorAll(".document-tab").forEach(tab => {
        tab.addEventListener("click", function () {
            selectedDocumentsStatus = this.dataset.status;

            document.querySelectorAll(".document-tab").forEach(item => {
                item.classList.remove("active");
            });

            this.classList.add("active");

            applyDocumentsOverviewFilter();
        });
    });

    document.addEventListener(
        "management-dashboard-update",
        refreshAdminDashboard
    );

    refreshAdminDashboard();
})();
