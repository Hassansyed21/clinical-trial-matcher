import { DurableObject } from "cloudflare:workers";

interface Env {
  TRIAL_MATCHER: DurableObjectNamespace<TrialMatcherContainer>;
  OPENAI_API_KEY?: string;
  OPENAI_MODEL?: string;
}

const PORT = 8501;
const STARTUP_TIMEOUT_MS = 8 * 60 * 1000;
const INACTIVITY_TIMEOUT_MS = 20 * 60 * 1000;

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname === "/healthz") {
      return Response.json({ status: "ok", service: "clinical-trial-matcher" });
    }

    const id = env.TRIAL_MATCHER.idFromName("clinical-trial-matcher-singleton");
    return env.TRIAL_MATCHER.get(id).fetch(request);
  },
};

export class TrialMatcherContainer extends DurableObject<Env> {
  private starting?: Promise<void>;

  async fetch(request: Request): Promise<Response> {
    this.starting ??= this.startAndWait().finally(() => {
      this.starting = undefined;
    });
    await this.starting;

    const url = new URL(request.url);
    url.protocol = "http:";
    url.host = "container";
    const forwarded = new Request(url, request);
    forwarded.headers.delete("host");
    forwarded.headers.set("x-forwarded-host", new URL(request.url).host);
    forwarded.headers.set("x-forwarded-proto", "https");

    return this.ctx.container!.getTcpPort(PORT).fetch(forwarded);
  }

  private async startAndWait(): Promise<void> {
    const container = this.ctx.container!;
    if (!container.running) {
      container.start({
        image: container.images.base,
        instance: "standard-1",
        enableInternet: true,
        env: {
          OPENAI_API_KEY: this.env.OPENAI_API_KEY ?? "",
          OPENAI_MODEL: this.env.OPENAI_MODEL ?? "gpt-4.1-mini",
          PORT: String(PORT),
        },
      });
    }

    await container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS);
    const port = container.getTcpPort(PORT);
    const attempts = Math.floor(STARTUP_TIMEOUT_MS / 2000);

    for (let attempt = 0; attempt < attempts; attempt++) {
      try {
        const response = await port.fetch("http://container/_stcore/health", {
          signal: AbortSignal.timeout(1500),
        });
        await response.body?.cancel();
        if (response.ok) return;
      } catch {
        // The container may still be booting; retry the readiness probe.
      }
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }

    throw new Error("Clinical Trial Matcher container did not become healthy in time.");
  }
}
