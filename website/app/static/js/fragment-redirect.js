/*
 * Redirects based on the URL fragment, which only the browser can see.
 * Data comes from the #redirect-data JSON block in fragment_redirect_page.html.
 */
(function () {
    const data = JSON.parse(document.getElementById('redirect-data').textContent);
    const fragment = window.location.hash.slice(1).toLowerCase();
    // A Map avoids matching built-in object keys such as "constructor"
    const target = new Map(Object.entries(data.map)).get(fragment) || data.fallback;

    // Only claim a redirect is happening when this script is able to do one
    document.getElementById('redirect-message').textContent = 'You are being redirected to';

    const link = document.getElementById('redirect-link');
    link.href = target;
    link.textContent = target;

    // replace() keeps the Back button from returning to this page
    window.location.replace(target);
})();
