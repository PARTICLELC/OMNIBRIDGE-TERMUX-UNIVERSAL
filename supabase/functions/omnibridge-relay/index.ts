import { createClient } from "npm:@supabase/supabase-js@2";

const encoder = new TextEncoder();

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store" },
  });
}

function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function validUuid(value: unknown): value is string {
  return typeof value === "string" &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

function cleanText(value: unknown, fallback: string, max: number): string {
  return typeof value === "string" && value.trim()
    ? value.trim().slice(0, max)
    : fallback;
}

async function getAdminClient() {
  const url = Deno.env.get("SUPABASE_URL");
  const secret = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  const keysRaw = Deno.env.get("SUPABASE_SECRET_KEYS");
  let key = secret || "";
  if (!key && keysRaw) {
    try { key = JSON.parse(keysRaw).default || ""; } catch { /* invalid secret map */ }
  }
  if (!url || !key) throw new Error("server configuration unavailable");
  return createClient(url, key, {
    auth: { autoRefreshToken: false, persistSession: false },
  });
}

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") return json({ error: "POST required" }, 405);

  const expected = Deno.env.get("OMNIBRIDGE_RELAY_TOKEN") || "";
  const auth = req.headers.get("authorization") || "";
  const supplied = auth.startsWith("Bearer ") ? auth.slice(7) : "";
  if (!expected || !supplied || !safeEqual(supplied, expected)) {
    return json({ error: "unauthorized" }, 401);
  }

  let body: Record<string, unknown>;
  try {
    const raw = await req.text();
    if (raw.length > 120_000) return json({ error: "request too large" }, 413);
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return json({ error: "JSON object required" }, 400);
    }
    body = parsed;
  } catch {
    return json({ error: "invalid JSON" }, 400);
  }

  let admin;
  try { admin = await getAdminClient(); }
  catch { return json({ error: "server configuration unavailable" }, 500); }

  if (body.op === "device_register") {
    if (!validUuid(body.device_id)) return json({ error: "valid device_id required" }, 400);
    const id = body.device_id.toLowerCase();
    const { data: old, error: lookupError } = await admin
      .from("omnibridge_devices").select("status").eq("device_id", id).maybeSingle();
    if (lookupError) return json({ error: "device lookup failed" }, 500);
    if (old?.status === "revoked") return json({ error: "device revoked; administrator review required" }, 403);
    const now = new Date().toISOString();
    const row = {
      device_id: id,
      device_name: cleanText(body.device_name, "Termux device", 120),
      platform: cleanText(body.platform, "Android / Termux", 120),
      client_version: cleanText(body.client_version, "2.0.0", 40),
      status: "active",
      last_seen_at: now,
      updated_at: now,
    };
    const { error } = await admin.from("omnibridge_devices").upsert(row, { onConflict: "device_id" });
    if (error) return json({ error: "device registration failed" }, 500);
    await admin.from("omnibridge_device_events").insert({
      device_id: id,
      event_type: old ? "device_reconnected" : "device_registered",
      details: { device_name: row.device_name, platform: row.platform },
    });
    return json({ ok: true, device: row });
  }

  if (body.op === "poll") {
    if (!validUuid(body.device_id)) return json({ error: "valid device_id required" }, 400);
    const id = body.device_id.toLowerCase();
    const { data: device, error: deviceError } = await admin
      .from("omnibridge_devices").select("status").eq("device_id", id).maybeSingle();
    if (deviceError) return json({ error: "device lookup failed" }, 500);
    if (!device || device.status !== "active") return json({ error: "device not active" }, 403);
    await admin.from("omnibridge_devices").update({ last_seen_at: new Date().toISOString() }).eq("device_id", id);
    const { data, error } = await admin.rpc("omnibridge_claim", { p_device_id: id });
    if (error) return json({ error: "queue claim failed" }, 500);
    return json({ job: Array.isArray(data) ? (data[0] ?? null) : null });
  }

  if (body.op === "complete") {
    if (!validUuid(body.id) || !validUuid(body.device_id)) {
      return json({ error: "valid job id and device_id required" }, 400);
    }
    const result = body.result ?? {};
    if (JSON.stringify(result).length > 100_000) return json({ error: "result too large" }, 413);
    const { data, error } = await admin.rpc("omnibridge_finish", {
      p_id: body.id,
      p_device_id: body.device_id,
      p_result: result,
      p_failed: body.failed === true,
    });
    if (error) return json({ error: "queue completion failed" }, 500);
    return json({ ok: data === true });
  }

  if (body.op === "device_list") {
    const { data, error } = await admin.from("omnibridge_devices")
      .select("device_id,device_name,platform,client_version,status,created_at,updated_at,last_seen_at")
      .order("last_seen_at", { ascending: false }).limit(100);
    if (error) return json({ error: "device list unavailable" }, 500);
    return json({ ok: true, devices: data ?? [] });
  }

  if (body.op === "device_revoke") {
    if (!validUuid(body.device_id)) return json({ error: "valid device_id required" }, 400);
    const id = body.device_id.toLowerCase();
    const { data, error } = await admin.from("omnibridge_devices")
      .update({ status: "revoked", updated_at: new Date().toISOString() })
      .eq("device_id", id).eq("status", "active")
      .select("device_id,device_name,status").maybeSingle();
    if (error) return json({ error: "device revoke failed" }, 500);
    if (!data) return json({ error: "active device not found" }, 404);
    await admin.from("omnibridge_device_events").insert({
      device_id: id, event_type: "device_revoked", details: { device_name: data.device_name },
    });
    return json({ ok: true, device: data });
  }

  return json({ error: "unsupported operation" }, 400);
});
