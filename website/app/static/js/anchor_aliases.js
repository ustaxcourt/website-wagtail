/***
 * Keeps old #fragment links working after an anchor is renamed.
 *
 * The page's aliases (old name -> new name) come from the AnchorAlias snippets,
 * rendered as JSON by includes/anchor_aliases.html. When the URL's #fragment
 * matches nothing on the page but is an old name, the fragment is replaced with
 * the new name. That's a normal in-page navigation: the browser scrolls to the
 * new anchor, the address bar shows the current name, and listeners such as
 * js/faq.js (which expands the matching question) see a hashchange.
 */
(function () {
    const data = document.getElementById('anchor-aliases');
    if (!data) return;

    let aliases;
    try {
        aliases = JSON.parse(data.textContent);
    } catch (e) {
        return;
    }

    function redirectAlias() {
        let id;
        try {
            id = decodeURIComponent(window.location.hash.slice(1));
        } catch (e) {
            return; // Malformed hash; leave it alone.
        }
        // A real element always wins, so an alias can never hide a current anchor.
        if (!id || document.getElementById(id)) return;
        if (!Object.prototype.hasOwnProperty.call(aliases, id)) return;
        const target = aliases[id];
        // Only jump to anchors that exist. This also means aliases never chain,
        // so two aliases pointing at each other can't loop.
        if (!document.getElementById(target)) return;
        // replace() rather than assigning location.hash, so Back doesn't return
        // to the old name and bounce forward again.
        window.location.replace('#' + encodeURIComponent(target));
    }

    redirectAlias();
    window.addEventListener('hashchange', redirectAlias);
})();
