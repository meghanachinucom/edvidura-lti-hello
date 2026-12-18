export function renderErrorPage(): string {
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>This page didn't load</title>
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
      body { font: 15px/1.5 system-ui, -apple-system, sans-serif; background: #F6F9FA; color: #0E1B21; display: grid; place-items: center; min-height: 100vh; margin: 0; padding: 1.5rem; }
      .card { max-width: 28rem; width: 100%; text-align: center; padding: 2rem; }
      h1 { font-family: "Plus Jakarta Sans", system-ui, sans-serif; font-weight: 800; letter-spacing: -0.02em; font-size: 1.5rem; margin: 0 0 0.5rem; }
      p { color: #4A5B66; margin: 0 0 1.5rem; }
      .actions { display: flex; gap: 0.5rem; justify-content: center; flex-wrap: wrap; }
      a, button { padding: 0.5rem 1rem; border-radius: 10px; font: inherit; font-weight: 700; min-height: 44px; cursor: pointer; text-decoration: none; border: 1px solid transparent; }
      .primary { background: #0F7B76; color: #fff; }
      .secondary { background: #fff; color: #0A4C4B; border-color: #DCE4E8; }
    </style>
  </head>
  <body>
    <div class="card">
      <svg width="56" height="56" viewBox="0 0 48 48" aria-hidden="true" style="margin:0 auto 1rem;display:block"><rect width="48" height="48" rx="13" fill="#0F7B76"/><path d="M12.5 14.5 L23 34.5 L33.2 15.6" stroke="#fff" stroke-width="5.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="36.4" cy="10.6" r="4.3" fill="#F27D26"/></svg>
      <h1>This page didn't load</h1>
      <p>Something went wrong on our end. You can try refreshing or head back home.</p>
      <div class="actions">
        <button class="primary" onclick="location.reload()">Try again</button>
        <a class="secondary" href="/">Go home</a>
      </div>
    </div>
  </body>
</html>`;
}
