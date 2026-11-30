let departmentComplianceChart = null;

const DEPARTMENT_CHART_COLOR = '#A60700';

function getDepartmentChartRows(data) {
    const departments = Array.isArray(data?.compliance_by_department)
        ? data.compliance_by_department
        : [];

    return departments
        .filter(department => Number(department.faculty_count) > 0)
        .map(department => ({
            name: String(department.program || 'Unnamed program'),
            label: String(department.short_name || department.program || 'Unnamed program'),
            facultyCount: Number(department.faculty_count) || 0,
            compliantCount: Number(department.fully_compliant_count) || 0,
            percentage: Math.max(0, Math.min(100, Number(department.compliance_percentage) || 0))
        }));
}

function showDepartmentChartEmptyState(canvas, emptyMessage, fallback, message) {
    if (departmentComplianceChart) {
        departmentComplianceChart.destroy();
        departmentComplianceChart = null;
    }

    if (canvas) canvas.hidden = true;
    if (fallback) fallback.remove();
    if (emptyMessage) {
        emptyMessage.textContent = message;
        emptyMessage.hidden = false;
    }
}

function createDepartmentChartSvg(rows) {
    const namespace = 'http://www.w3.org/2000/svg';
    const width = Math.max(560, rows.length * 84 + 100);
    const height = 280;
    const left = 54;
    const right = 20;
    const top = 18;
    const bottom = 70;
    const chartHeight = height - top - bottom;
    const chartWidth = width - left - right;
    const step = chartWidth / rows.length;
    const barWidth = Math.min(44, step * 0.58);
    const svg = document.createElementNS(namespace, 'svg');

    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Compliance rate by program, shown as percentages from zero to one hundred.');
    svg.classList.add('department-chart-fallback');

    const addElement = (tag, attributes, textContent) => {
        const element = document.createElementNS(namespace, tag);
        Object.entries(attributes || {}).forEach(([name, value]) => element.setAttribute(name, String(value)));
        if (textContent !== undefined) element.textContent = textContent;
        svg.appendChild(element);
        return element;
    };

    [0, 25, 50, 75, 100].forEach(value => {
        const y = top + chartHeight - (value / 100) * chartHeight;

        addElement('text', { x: left - 10, y: y + 4, 'text-anchor': 'end', class: 'department-chart-axis-label' }, `${value}%`);
    });

    rows.forEach((department, index) => {
        const x = left + step * index + (step - barWidth) / 2;
        const barHeight = (department.percentage / 100) * chartHeight;
        const y = top + chartHeight - barHeight;
        const bar = addElement('rect', {
            x,
            y,
            width: barWidth,
            height: Math.max(0, barHeight),
            rx: 5,
            class: 'department-chart-bar'
        });
        const title = document.createElementNS(namespace, 'title');
        title.textContent = `${department.name}: ${department.percentage}% (${department.compliantCount} of ${department.facultyCount} faculty fully compliant)`;
        bar.appendChild(title);

        addElement('text', {
            x: left + step * index + step / 2,
            y: top + chartHeight + 22,
            'text-anchor': 'middle',
            class: 'department-chart-category'
        }, department.label);
    });

    addElement('text', {
        x: 15,
        y: top + chartHeight / 2,
        transform: `rotate(-90 15 ${top + chartHeight / 2})`,
        'text-anchor': 'middle',
        class: 'department-chart-axis-title'
    }, 'Compliance rate');

    return svg;
}

function updateDepartmentComplianceChart(data) {
    const canvas = document.getElementById('compliance-by-department-chart');
    const emptyMessage = document.getElementById('department-chart-empty');
    const wrapper = canvas?.parentElement;

    if (!canvas || !wrapper) return;

    const rows = getDepartmentChartRows(data);
    let fallback = wrapper.querySelector('.department-chart-fallback');

    if (!rows.length) {
        showDepartmentChartEmptyState(
            canvas,
            emptyMessage,
            fallback,
            'No program compliance data available.'
        );
        return;
    }

    if (emptyMessage) emptyMessage.hidden = true;

    if (typeof Chart === 'undefined') {
        if (departmentComplianceChart) {
            departmentComplianceChart.destroy();
            departmentComplianceChart = null;
        }

        canvas.hidden = true;
        fallback?.remove();
        fallback = createDepartmentChartSvg(rows);
        wrapper.appendChild(fallback);
        return;
    }

    fallback?.remove();
    canvas.hidden = false;

    const labels = rows.map(row => row.label);
    const percentages = rows.map(row => row.percentage);
    const tooltipLabel = context => {
        const department = rows[context.dataIndex];
        return [
            `Compliance rate: ${department.percentage}%`,
            `Fully compliant: ${department.compliantCount} of ${department.facultyCount} faculty`
        ];
    };

    const options = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { display: false },
            tooltip: { callbacks: { title: items => rows[items[0].dataIndex].name, label: tooltipLabel } }
        },
        scales: {
            x: {
                grid: { display: false },
                border: { display: false },
                ticks: { color: '#222222', font: { size: 10 }, maxRotation: 0, minRotation: 0, autoSkip: false },
                title: { display: false }
            },
            y: {
                beginAtZero: true,
                max: 100,
                ticks: {
                    stepSize: 25,
                    color: '#667085',
                    callback: value => `${value}%`
                },
                grid: { display: false },
                border: { display: false },
                title: { display: true, text: 'Compliance Rate', color: '#667085' }
            }
        }
    };

    if (!departmentComplianceChart) {
        departmentComplianceChart = new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Compliance Rate',
                    data: percentages,
                    backgroundColor: DEPARTMENT_CHART_COLOR,
                    borderRadius: 6,
                    barPercentage: 0.9,
                    categoryPercentage: 1,
                    maxBarThickness: 48
                }]
            },
            options
        });
        return;
    }

    departmentComplianceChart.data.labels = labels;
    departmentComplianceChart.data.datasets[0].data = percentages;
    departmentComplianceChart.options = options;
    departmentComplianceChart.update();
}
