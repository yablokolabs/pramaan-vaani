// Pramaan Vaani live check: a thin proxy that holds the Sarvam key so the demo page can send a
// visitor's own Form 16 and AIS to Document AI and Prism. It stores no document and no result.
// Limits: images or PDFs up to 5 MB, a daily cap on checks, and job results readable only for jobs
// this server started in the last hour.
const SARVAM = "https://api.sarvam.ai";
const MAX_BYTES = 5 * 1024 * 1024;
const TYPES = ["image/png", "image/jpeg", "application/pdf"];
const JOBS_PER_CHECK = 6; // 3 pages x 2 reads

function istDay() {
  return new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 10);
}

function cors(env, req) {
  const origin = req.headers.get("Origin") || "";
  const ok = origin === env.ALLOWED_ORIGIN || origin.startsWith("http://localhost");
  return {
    "Access-Control-Allow-Origin": ok ? origin : env.ALLOWED_ORIGIN,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

function json(env, req, body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...cors(env, req) } });
}

async function count(env, kind, add) {
  const key = `${istDay()}:${kind}`;
  const n = parseInt((await env.LIMITS.get(key)) || "0", 10);
  if (add) await env.LIMITS.put(key, String(n + add), { expirationTtl: 3 * 86400 });
  return n;
}

async function sarvam(env, path, init = {}) {
  const headers = { "api-subscription-key": env.SARVAM_API_KEY, ...(init.headers || {}) };
  const r = await fetch(SARVAM + path, { ...init, headers });
  const text = await r.text();
  return new Response(text, { status: r.status, headers: { "Content-Type": "application/json" } });
}

async function startJob(env, req, kind) {
  const jobsCap = parseInt(env.DAILY_CHECKS, 10) * JOBS_PER_CHECK;
  if ((await count(env, "jobs", 0)) >= jobsCap) {
    return json(env, req, { error: "daily_limit", message: "Today's free checks are used up. Please try again tomorrow." }, 429);
  }
  const form = await req.formData();
  const file = form.get("file");
  if (!file || typeof file === "string") return json(env, req, { error: "no_file" }, 400);
  if (!TYPES.includes(file.type)) return json(env, req, { error: "bad_type", message: "Use a PNG, JPG or PDF." }, 400);
  if (file.size > MAX_BYTES) return json(env, req, { error: "too_big", message: "Each file must be under 5 MB." }, 413);
  const out = new FormData();
  out.append("file", file, file.name || "page");
  out.append("language", "en-IN");
  if (kind === "extract") {
    const schema = form.get("schema");
    if (!schema || schema.length > 20000) return json(env, req, { error: "bad_schema" }, 400);
    out.append("schema", schema);
  } else {
    out.append("output_format", "md");
  }
  const r = await sarvam(env, `/doc-ai/v1/job/${kind}`, { method: "POST", body: out });
  const body = await r.json().catch(() => ({}));
  if (r.ok && body.job_id) {
    await env.LIMITS.put(`job:${body.job_id}`, "1", { expirationTtl: 3600 });
    await count(env, "jobs", 1);
  }
  return json(env, req, body, r.status);
}

async function jobInfo(env, req, id, what) {
  if (!/^[A-Za-z0-9_-]{6,80}$/.test(id) || !(await env.LIMITS.get(`job:${id}`))) {
    return json(env, req, { error: "unknown_job" }, 404);
  }
  const r = await sarvam(env, `/doc-ai/v1/job/${id}/${what}`);
  return new Response(await r.text(), { status: r.status, headers: { "Content-Type": "application/json", ...cors(env, req) } });
}

async function decide(env, req) {
  const cap = parseInt(env.DAILY_CHECKS, 10) * 3;
  if ((await count(env, "prism", 0)) >= cap) return json(env, req, { error: "daily_limit" }, 429);
  const body = await req.json().catch(() => null);
  if (!body || typeof body.state !== "string" || typeof body.questions !== "object" || body.state.length > 60000) {
    return json(env, req, { error: "bad_request" }, 400);
  }
  await count(env, "prism", 1);
  const r = await sarvam(env, "/v2/systemone", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model: "sarvam-prism", state: body.state, questions: body.questions }),
  });
  return new Response(await r.text(), { status: r.status, headers: { "Content-Type": "application/json", ...cors(env, req) } });
}

export default {
  async fetch(req, env) {
    if (req.method === "OPTIONS") return new Response(null, { headers: cors(env, req) });
    const url = new URL(req.url);
    const p = url.pathname;
    try {
      if (p === "/health") {
        const jobs = await count(env, "jobs", 0);
        const left = Math.max(0, parseInt(env.DAILY_CHECKS, 10) - Math.ceil(jobs / JOBS_PER_CHECK));
        return json(env, req, { ok: true, key: Boolean(env.SARVAM_API_KEY), checks_left_today: left });
      }
      if (req.method === "POST" && (p === "/job/extract" || p === "/job/parse")) return await startJob(env, req, p.split("/")[2]);
      const m = p.match(/^\/job\/([^/]+)\/(status|results)$/);
      if (req.method === "GET" && m) return await jobInfo(env, req, m[1], m[2]);
      if (req.method === "POST" && p === "/decide") return await decide(env, req);
      return json(env, req, { error: "not_found" }, 404);
    } catch (e) {
      return json(env, req, { error: "server_error", message: String(e).slice(0, 200) }, 500);
    }
  },
};
