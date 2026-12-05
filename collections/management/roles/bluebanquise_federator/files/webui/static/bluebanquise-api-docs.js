// bluebanquise-api-docs.js: API explorer page of the federator (api_docs.html).
//
// Swagger UI (static/swagger-ui/, vendored: the page works without Internet access) shows the
// OpenAPI description of the pack chosen in the select. Each option holds the URL of a description,
// relative to the federator (<base href>): resolved here against the page, so it follows the pack
// prefix. A pack that is stopped only shows its own load error.
//
// Requests of "Try it out" go to the pack on the same address (the description's server URL is
// relative to it), so the browser adds the WebUI login it keeps: levels, JSON-only writes and
// failed logins throttling apply as for any client. validatorUrl is null: otherwise Swagger UI sends
// the description to validator.swagger.io.

const packSelect = document.getElementById('api-pack');


function selectedFromAddress() {
  const name = new URLSearchParams(window.location.search).get('pack');
  for (const option of packSelect.options) {
    if (option.dataset.name === name) {
      packSelect.value = option.value;
    }
  }
}


function showDescription() {
  const url = new URL(packSelect.value, document.baseURI).href;
  SwaggerUIBundle({
    dom_id: '#swagger-ui',
    url: url,
    validatorUrl: null,
    deepLinking: false,
    displayOperationId: true,
    defaultModelsExpandDepth: 0,
    requestInterceptor: function (request) {
      request.credentials = 'same-origin';
      return request;
    },
  });
  // Keep the chosen pack in the address, so the page can be bookmarked or reloaded
  const name = packSelect.options[packSelect.selectedIndex].dataset.name;
  const address = new URL(window.location.href);
  address.searchParams.set('pack', name);
  window.history.replaceState(null, '', address);
}


// Swagger UI has its own dark theme, under the "dark-mode" class of <html>. It follows the WebUI
// theme (currentTheme() of bluebanquise-webui.js, loaded before): at start, when the moon/sun
// button changes data-theme, and when the system theme changes. Nothing is reloaded.
function followTheme() {
  document.documentElement.classList.toggle('dark-mode', currentTheme() === 'dark');
}


packSelect.addEventListener('change', showDescription);
selectedFromAddress();
followTheme();
new MutationObserver(followTheme).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', followTheme);
showDescription();
