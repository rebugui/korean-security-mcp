import { timingSafeEqual } from "node:crypto"
import { once } from "node:events"
import { createServer as createHttpServer, type Server as HttpServer } from "node:http"
import type { Server } from "@modelcontextprotocol/sdk/server/index.js"
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js"

const maxBody = 1024 * 1024

function windowLimit(name: string, fallback: number, seconds: number) {
  const limit = Number(process.env[name] ?? fallback)
  if (!Number.isSafeInteger(limit) || limit < 1) throw new Error("Invalid " + name)
  const requests: number[] = []
  return {
    requests,
    retryAfter(now: number) {
      while (requests.length && requests[0] + seconds <= now) requests.shift()
      return requests.length < limit ? 0 : Math.ceil(requests[0] + seconds - now)
    },
  }
}

export async function listenHttp(createServer: () => Server, port: number): Promise<HttpServer> {
  if (!Number.isInteger(port) || port < 0 || port > 65535) throw new Error("Invalid port")
  const token = process.env.KSEC_HTTP_TOKEN
  if (token !== undefined && (!/^[!-~]+$/.test(token) || token === process.env.LAW_OC?.trim())) {
    throw new Error("KSEC_HTTP_TOKEN must be printable ASCII without spaces and distinct from LAW_OC")
  }
  const auth = token && Buffer.from("Bearer " + token)
  const windows = [windowLimit("KSEC_HTTP_RPM", 60, 60), windowLimit("KSEC_HTTP_DAILY", 1000, 86400)]

  const http = createHttpServer(async (req, res) => {
    const reject = (status: number, headers = {}) => {
      req.resume()
      res.writeHead(status, headers).end()
    }
    try {
      const { host, origin, authorization } = req.headers
      const hosts = ["localhost", "127.0.0.1"].map(name => name + ":" + req.socket.localPort)
      if (!host || !hosts.includes(host.toLowerCase())) return reject(403)
      if (origin !== undefined && !hosts.some(h => origin === "http://" + h)) return reject(403)
      if (req.url?.includes("?")) return reject(400)
      if (req.url !== "/mcp") return reject(404)
      if (req.method !== "POST") return reject(405, { Allow: "POST" })
      if (auth) {
        const supplied = Buffer.from(authorization ?? "")
        if (auth.length !== supplied.length || !timingSafeEqual(auth, supplied)) {
          return reject(401, { "WWW-Authenticate": "Bearer" })
        }
      }

      // One shared budget for all clients, independent of forwarded headers.
      const now = performance.now() / 1000
      const retry = Math.max(...windows.map(w => w.retryAfter(now)))
      if (retry) return reject(429, { "Retry-After": retry })
      for (const window of windows) window.requests.push(now)

      const chunks: Buffer[] = []
      let size = 0
      for await (const chunk of req.iterator({ destroyOnReturn: false })) {
        size += chunk.length
        if (size > maxBody) return reject(413)
        chunks.push(chunk)
      }
      let body: unknown
      try {
        body = JSON.parse(Buffer.concat(chunks).toString("utf8"))
      } catch {
        return reject(400)
      }
      if (Array.isArray(body) || !body || typeof body !== "object") return reject(400)
      if (res.destroyed) return

      const server = createServer()
      const transport = new StreamableHTTPServerTransport({
        sessionIdGenerator: undefined, enableJsonResponse: true,
      })
      res.once("close", () => { void server.close().catch(() => {}) })
      await server.connect(transport)
      await transport.handleRequest(req, res, body)
    } catch {
      if (!res.headersSent) reject(500)
      else res.destroy()
    }
  })
  http.listen(port, "127.0.0.1")
  await once(http, "listening")
  return http
}
