/* Preserve continuous values without executable template code or style attributes. */
(() => {
    const sheet = document.getElementById('runtime-values').sheet;
    const rules = new WeakMap();
    const initialized = new WeakSet();
    let nextId = 0;
    window.portalStyle = element => {
        if (!rules.has(element)) {
            const id = 'r' + ++nextId;
            element.dataset.styleRule = id;
            const selector = Array(3).fill(':is(#__isubmit_runtime_values, [data-style-rule="' + id + '"])').join('');
            const index = sheet.insertRule(selector + ' {}', sheet.cssRules.length);
            rules.set(element, sheet.cssRules[index]);
        }
        return rules.get(element).style;
    };
    const initialize = root => {
        const selector = '[data-style-width],[data-style-reviewed],[data-style-pending]';
        const elements = [...root.querySelectorAll(selector)];
        if (root.matches?.(selector)) elements.unshift(root);
        elements.forEach(element => {
            if (initialized.has(element)) return;
            initialized.add(element);
            const declarations = window.portalStyle(element);
            [['width','width'],['reviewed','--reviewed'],['pending','--pending']].forEach(([key,property]) => {
                const value = element.dataset['style' + key[0].toUpperCase() + key.slice(1)];
                if (value !== undefined) declarations.setProperty(property, value);
            });
        });
    };
    // Observe while HTML is parsed so server values are installed before paint.
    new MutationObserver(records => records.forEach(record => {
            record.addedNodes.forEach(node => { if (node.nodeType === 1) initialize(node); });
            record.removedNodes.forEach(node => {
                if (node.nodeType !== 1 || node.isConnected) return;
                [node, ...node.querySelectorAll('[data-style-rule]')].forEach(element => {
                    const rule = rules.get(element);
                    if (!rule) return;
                    const index = [...sheet.cssRules].indexOf(rule);
                    if (index >= 0) sheet.deleteRule(index);
                    rules.delete(element);
                    initialized.delete(element);
                });
            });
        })).observe(document.documentElement, {childList:true,subtree:true});
    document.addEventListener('DOMContentLoaded', () => initialize(document), {once:true});
})();
