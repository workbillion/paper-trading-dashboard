const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type"
};
function json(obj, status) {
  return new Response(JSON.stringify(obj), { status: status || 200, headers: Object.assign({ "Content-Type": "application/json" }, CORS) });
}
async function sha256(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, "0")).join("");
}
// id is the stable identity a PIN is bound to; name is only the display name,
// so renaming never changes the participant's PIN.
function ensureIds(data) {
  (data.participants || []).forEach(p => { if (!p.id) p.id = p.name; });
  return data;
}
async function loadData(env) {
  const raw = await env.LEADERBOARD.get("data");
  if (!raw) return null;
  return ensureIds(JSON.parse(raw));
}
function findParticipant(data, body) {
  const id = String(body.id || "");
  const name = String(body.name || "");
  return (data.participants || []).find(p => (id && p.id === id) || (!id && name && p.name === name)) || null;
}
async function verifyPin(env, participant, pin) {
  const pinsRaw = await env.LEADERBOARD.get("pin_hashes");
  const hashes = pinsRaw ? JSON.parse(pinsRaw) : {};
  const key = participant.id || participant.name;
  if (!hashes[key]) return false;
  const hash = await sha256(key + ":" + pin);
  return hash === hashes[key];
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { headers: CORS });
    if (url.pathname === "/data" && request.method === "GET") {
      const data = await loadData(env);
      if (!data) return json({ error: "no data" }, 404);
      return json(data);
    }
    if ((url.pathname === "/update" || url.pathname === "/rename") && request.method === "POST") {
      let body;
      try { body = await request.json(); } catch (e) { return json({ error: "bad json" }, 400); }
      const pin = String(body.pin || "");
      if (!pin || (!body.id && !body.name)) {
        return json({ error: "input tidak valid" }, 400);
      }
      const data = await loadData(env);
      if (!data) return json({ error: "no data" }, 404);
      const p = findParticipant(data, body);
      if (!p) return json({ error: "peserta tidak ditemukan" }, 404);
      if (!(await verifyPin(env, p, pin))) return json({ error: "PIN salah" }, 401);

      if (url.pathname === "/rename") {
        const newName = String(body.new_name || "").trim().replace(/\s+/g, " ");
        if (newName.length < 1 || newName.length > 24 || !/^[\p{L}\p{N}][\p{L}\p{N} ._-]*$/u.test(newName)) {
          return json({ error: "Nama 1-24 karakter, huruf/angka/spasi/titik/strip saja." }, 400);
        }
        if (newName.toLowerCase() === String(p.name).toLowerCase()) {
          return json({ error: "Nama baru sama dengan nama sekarang." }, 400);
        }
        const taken = data.participants.some(x => x !== p && String(x.name).toLowerCase() === newName.toLowerCase());
        if (taken) return json({ error: "Nama itu sudah dipakai peserta lain." }, 409);
        p.name = newName;
      } else {
        const amount = Number(body.amount);
        if (!isFinite(amount) || amount < 0 || amount > 1000000) {
          return json({ error: "input tidak valid" }, 400);
        }
        p.amount = Math.round(amount * 100) / 100;
      }
      data.updated_at = new Date().toISOString().slice(0, 10);
      await env.LEADERBOARD.put("data", JSON.stringify(data));
      return json({ ok: true, data: data });
    }
    return json({ error: "not found" }, 404);
  }
};
