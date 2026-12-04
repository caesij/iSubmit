// Reuse the table's cells and controls so mobile and desktop share the same state.
document.querySelectorAll('table.mobile-card-table').forEach(table => {
    const headerRow = table.tHead?.rows[0];
    const headings = Array.from(headerRow?.cells ?? []);
    const labels = headings.map(heading =>
        Array.from(heading.childNodes, node => node.textContent.trim())
            .filter(Boolean)
            .join(' ')
    );
    const bulkColumn = headings.findIndex(heading => heading.querySelector('input[type="checkbox"]'));
    const titleColumn = labels.findIndex(Boolean);

    table.setAttribute('role', 'table');
    if (headerRow) {
        table.tHead.setAttribute('role', 'rowgroup');
        headerRow.setAttribute('role', 'row');
        headings.forEach(heading => heading.setAttribute('role', 'columnheader'));
    }

    if (bulkColumn >= 0) {
        headings[bulkColumn].classList.add('mobile-card-select-all');
    }

    const updateRows = () => {
        let hasRecords = false;

        for (const body of table.tBodies) {
            body.setAttribute('role', 'rowgroup');
            for (const row of body.rows) {
                row.setAttribute('role', 'row');
                const isMessage = row.cells.length === 1 && row.cells[0].colSpan > 1;
                if (!isMessage) hasRecords = true;

                for (const [column, cell] of Array.from(row.cells).entries()) {
                    cell.setAttribute('role', cell.tagName === 'TH' ? 'rowheader' : 'cell');
                    const label = labels[column] ?? '';
                    const isAction = /^actions?$/i.test(label);
                    const isSelection = column === bulkColumn;
                    cell.classList.toggle('mobile-card-wide', isMessage || isAction || isSelection || column === titleColumn);
                    cell.classList.toggle('mobile-card-selection', isSelection && !isMessage);
                    if (isMessage || isAction) continue;
                    if (isSelection) {
                        cell.dataset.mobileLabel = 'Select';
                    } else if (label) {
                        cell.dataset.mobileLabel = label;
                    }
                }
            }
        }

        table.classList.toggle('mobile-card-empty', !hasRecords);
    };

    updateRows();
    table.setAttribute('data-mobile-cards-ready', '');
    // Live dashboard and submission updates replace rows or entire table bodies.
    new MutationObserver(updateRows).observe(table, { childList: true, subtree: true });
});
