// Telegram's public post_message flow, with the explicit origin required by
// its live /auth endpoint. Identity is accepted only by the Worker's JWT checks.
const TELEGRAM_ORIGIN = 'https://oauth.telegram.org';

export function createTelegramLogin(browser = window) {
  let dispose;
  function close() { dispose?.(); dispose = null; }
  return {
    close,
    auth(options, callback) {
      close();
      if (!/^[1-9][0-9]{4,15}$/.test(String(options?.client_id)) || typeof options.nonce !== 'string' || !options.nonce) throw new Error('Invalid login options');
      const location = new URL(browser.location.href);
      const url = new URL('/auth', TELEGRAM_ORIGIN);
      url.search = new URLSearchParams({
        response_type: 'post_message', client_id: String(options.client_id),
        origin: location.origin, redirect_uri: location.origin + location.pathname,
        scope: 'openid profile', nonce: options.nonce, lang: 'en'
      }).toString();
      const popup = browser.open(url.href, 'bmes_telegram_login', 'width=550,height=650,status=0,location=0,menubar=0,toolbar=0');
      if (!popup) throw new Error('Login popup blocked');
      let finished = false;
      let timer;
      const cleanup = () => {
        browser.removeEventListener('message', receive);
        browser.clearInterval(timer);
        try { if (!popup.closed) popup.close(); } catch { /* Already detached. */ }
      };
      const finish = value => {
        if (finished) return;
        finished = true; cleanup(); dispose = null; callback(value);
      };
      const receive = event => {
        if (event.origin !== TELEGRAM_ORIGIN || event.source !== popup) return;
        let data = event.data;
        try { if (typeof data === 'string') data = JSON.parse(data); } catch { return; }
        if (!data || data.event !== 'auth_result') return;
        if (data.error) { finish(null); return; }
        if (typeof data.result !== 'string' || data.result.length > 12000) return;
        finish({ id_token: data.result });
      };
      browser.addEventListener('message', receive);
      timer = browser.setInterval(() => { if (popup.closed) finish(null); }, 250);
      dispose = () => { finished = true; cleanup(); };
      try { popup.focus(); } catch { /* The user can still select the popup. */ }
    }
  };
}
