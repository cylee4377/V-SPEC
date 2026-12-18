/**
 * Vercel Serverless Function: GET /api/health
 * Node.js 20 ESM, zero external dependencies.
 */

const ALLOWED_MODELS = ["gemini-3.8-flash", "gemini-4-hydrogen"];

function setCorsHeaders(res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
}

export default function handler(req, res) {
  setCorsHeaders(res);

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  if (req.method !== "GET") {
    return res.status(405).json({ ok: false, error: "Method Not Allowed. Use GET." });
  }

  const apiConfigured = Boolean(process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY.trim());

  return res.status(200).json({
    ok: true,
    api_configured: apiConfigured,
    runtime: "vercel-node",
    allowed_models: ALLOWED_MODELS,
  });
}
