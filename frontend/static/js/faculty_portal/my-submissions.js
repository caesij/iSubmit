/* Extracted without changing parser execution order. */
(() => {
    const config = document.currentScript.dataset;
    document.addEventListener("DOMContentLoaded", function () {
        const tableBody = document.getElementById("my-submissions-body");

        const statsElements = {
            totalSubmitted: document.getElementById("stat-total-submitted"),
            approved: document.getElementById("stat-approved"),
            underReview: document.getElementById("stat-under-review"),
            returned: document.getElementById("stat-returned")
        };

        let refreshController = null;

        async function refreshMySubmissions() {
            if (!tableBody) {
                return;
            }

            refreshController?.abort();
            refreshController = new AbortController();

            try {
                const response = await fetch(
                    config.submissionsDataUrl + window.location.search,
                    {
                        method: "GET",
                        cache: "no-store",
                        headers: {
                            "X-Requested-With": "XMLHttpRequest"
                        },
                        signal: refreshController.signal
                    }
                );

                if (!response.ok) {
                    throw new Error("Unable to refresh submissions.");
                }

                const data = await response.json();

                tableBody.innerHTML = data.rows_html;

                Object.entries(statsElements).forEach(([key, element]) => {
                    if (element && data.stats[key === "totalSubmitted" ? "total_submitted" : key === "underReview" ? "under_review" : key]) {
                        element.textContent = data.stats[key === "totalSubmitted" ? "total_submitted" : key === "underReview" ? "under_review" : key];
                    } else if (element) {
                        element.textContent = 0;
                    }
                });

            } catch (error) {
                if (error.name !== "AbortError") {
                    console.error("My Submissions refresh failed:", error);
                }
            }
        }

        document.addEventListener("my-submissions-update", refreshMySubmissions);
    });
})();
