// ==UserScript==
// @name         Auction Explorer - OLX refresh
// @version      1.0
// @description  When Auction Explorer opens an OLX cars page, send that page's listings back to the app.
// @match        https://www.olx.in/*
// @run-at       document-start
// @grant        none
// ==/UserScript==
// Does nothing on normal OLX browsing: it only runs when the address ends with #ae=<locations>.
(() => {
  const m = location.hash.match(/^#ae=([a-z,]+)/);
  if (!m) return;
  const [loc, ...next] = m[1].split(',');
  const area = (location.pathname.match(/_g(\d+)/) || [])[1];
  const run = async () => {
    const box = document.createElement('div');
    box.style.cssText = 'position:fixed;z-index:999999;top:0;left:0;right:0;padding:14px;background:#2563eb;color:#fff;font:600 15px system-ui;text-align:center';
    document.body.appendChild(box);
    const say = t => box.textContent = `Auction Explorer (${loc}): ${t}`;
    try {
      const items = [];
      for (let p = 0; p < 20; p++) {
        say(`reading page ${p + 1}, ${items.length} cars so far…`);
        const r = await fetch(`/api/relevance/v4/search?category=84&location=${area}&page=${p}&size=40&platform=web-desktop`);
        if (!r.ok) break;
        const j = await r.json();
        if (!j.data || !j.data.length) break;
        items.push(...j.data);
        if (p + 1 >= ((j.metadata && j.metadata.total_pages) || 1)) break;
        await new Promise(r => setTimeout(r, 1200));
      }
      if (!items.length) throw new Error('OLX returned no cars. Your saved data is unchanged.');
      const L = ['SUBLOCALITY_LEVEL_1_name', 'ADMIN_LEVEL_3_name', 'ADMIN_LEVEL_1_name'];
      const slim = items.map(i => ({ id: i.id, title: i.title, price: { value: { raw: i.price && i.price.value && i.price.value.raw } },
        parameters: (i.parameters || []).map(p => ({ key: p.key, key_name: p.key_name, value: p.value, value_name: p.value_name })),
        locations_resolved: Object.fromEntries(L.map(k => [k, (i.locations_resolved || {})[k]])), created_at: i.created_at,
        user_name: i.user_name, is_business: i.is_business, certified_car: i.certified_car, is_kyc_verified_user: i.is_kyc_verified_user,
        images: new Array((i.images || []).length).fill(0), description: (i.description || '').slice(0, 300), car_body_type: i.car_body_type }));
      const gz = await new Response(new Blob([JSON.stringify(slim)]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
      let s = ''; new Uint8Array(gz).forEach(b => s += String.fromCharCode(b));
      say(`sending ${slim.length} cars…`);
      location.href = `http://localhost:8501/receive?loc=${loc}&next=${next.join(',')}#` + btoa(s).replace(/\+/g, '-').replace(/\//g, '_');
    } catch (e) { say('failed: ' + e.message); }
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', run); else run();
})();
