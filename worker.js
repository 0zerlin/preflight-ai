export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/api/waitlist" && request.method === "POST") {
      try {
        const contentType = request.headers.get("content-type") || "";
        let email = "";
        let note = "";

        if (contentType.includes("application/json")) {
          const body = await request.json();
          email = String(body.email || "").trim().toLowerCase();
          note = String(body.note || "").trim().slice(0, 200);
        } else {
          const formData = await request.formData();
          email = String(formData.get("email") || "").trim().toLowerCase();
          note = String(formData.get("note") || "").trim().slice(0, 200);
        }

        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(email)) {
          return new Response(
            JSON.stringify({ ok: false, error: "Please enter a valid email address." }),
            { status: 400, headers: { "content-type": "application/json" } }
          );
        }

        const key = `email:${email}`;
        const payload = JSON.stringify({
          email,
          note,
          created_at: new Date().toISOString(),
        });

        await env.WAITLIST.put(key, payload);

        return new Response(
          JSON.stringify({ ok: true, message: "You are on the Pro waitlist." }),
          { status: 201, headers: { "content-type": "application/json" } }
        );
      } catch (err) {
        return new Response(
          JSON.stringify({ ok: false, error: "Could not save your request right now." }),
          { status: 500, headers: { "content-type": "application/json" } }
        );
      }
    }

    return env.ASSETS.fetch(request);
  },
};
