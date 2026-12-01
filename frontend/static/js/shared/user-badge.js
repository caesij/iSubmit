(() => {
    const badges = document.querySelectorAll('[data-user-badge-name]');
    if (!badges.length) return;

    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d');

    const fitName = (element) => {
        const container = element.parentElement;
        if (!container || !context) return;

        window.portalStyle(element).fontSize = '';
        const styles = window.getComputedStyle(element);
        const baseSize = Number.parseFloat(styles.fontSize) || 14;
        const minimumSize = 10;
        const availableWidth = Math.max(container.clientWidth, 1);
        const fontFamily = styles.fontFamily || 'Arial, sans-serif';
        const fontWeight = styles.fontWeight || '700';

        context.font = `${fontWeight} ${baseSize}px ${fontFamily}`;
        const textWidth = context.measureText(element.textContent.trim()).width;
        const fittedSize = textWidth > availableWidth
            ? Math.max(minimumSize, baseSize * availableWidth / textWidth)
            : baseSize;

        window.portalStyle(element).fontSize = `${fittedSize.toFixed(2)}px`;
        window.portalStyle(element).whiteSpace = fittedSize <= minimumSize && textWidth > availableWidth
            ? 'normal'
            : 'nowrap';
    };

    badges.forEach((element) => {
        fitName(element);
        if ('ResizeObserver' in window) {
            const observer = new ResizeObserver(() => fitName(element));
            observer.observe(element.parentElement);
        } else {
            window.addEventListener('resize', () => fitName(element), { passive: true });
        }
    });
})();
