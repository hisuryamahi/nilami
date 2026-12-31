// One click from an OLX cars page: reads the page's own search results (about 7 requests, 1.2 s apart),
// then opens Auction Explorer, which imports them. Run from the bookmarklet or paste in the console (F12).
(async () => {
  const APP = 'http://127.0.0.1:8501', LOC = '__LOC__';
  const loc = (location.pathname.match(/_g(\d+)/) || [])[1], cat = (location.pathname.match(/_c(\d+)/) || [])[1];
  if (!loc || !cat) { alert('Open an OLX cars listing page for a city first.'); return; }
  const items = [];
  for (let p = 0; p < 20; p++) {
    const r = await fetch(`/api/relevance/v4/search?category=${cat}&location=${loc}&page=${p}&size=40&platform=web-desktop`);
    if (!r.ok) break;
    const j = await r.json();
    if (!j.data || !j.data.length) break;
    items.push(...j.data);
    document.title = `OLX export: ${items.length} listings…`;
    if (p + 1 >= ((j.metadata && j.metadata.total_pages) || 1)) break;
    await new Promise(r => setTimeout(r, 1200));
  }
  const L = ['SUBLOCALITY_LEVEL_1_name', 'ADMIN_LEVEL_3_name', 'ADMIN_LEVEL_1_name'];
  const slim = items.map(i => ({ id: i.id, title: i.title, price: { value: { raw: i.price && i.price.value && i.price.value.raw } },
    parameters: (i.parameters || []).map(p => ({ key: p.key, key_name: p.key_name, value: p.value, value_name: p.value_name })),
    locations_resolved: Object.fromEntries(L.map(k => [k, (i.locations_resolved || {})[k]])), created_at: i.created_at,
    user_name: i.user_name, is_business: i.is_business, certified_car: i.certified_car, is_kyc_verified_user: i.is_kyc_verified_user,
    images: new Array((i.images || []).length).fill(0), description: (i.description || '').slice(0, 300), car_body_type: i.car_body_type }));
  const gz = await new Response(new Blob([JSON.stringify(slim)]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  let s = ''; new Uint8Array(gz).forEach(b => s += String.fromCharCode(b));
  location.href = `${APP}/receive?loc=${LOC}#` + btoa(s).replace(/\+/g, '-').replace(/\//g, '_');
})();
