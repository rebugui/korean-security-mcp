import { request, type Server as HttpServer } from "node:http"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { Server } from "@modelcontextprotocol/sdk/server/index.js"
import { Client } from "@modelcontextprotocol/sdk/client/index.js"
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js"
import { listenHttp } from "../src/http.js"
import { registerTools } from "../src/tool-registry.js"

function createServer() {
  const server = new Server({ name: "test", version: "1" }, { capabilities: { tools: {} } })
  registerTools(server, "")
  return server
}

let http: HttpServer | undefined
async function start() {
  http = await listenHttp(createServer, 0)
  const address = http.address()
  if (!address || typeof address === "string") throw new Error("No TCP address")
  expect(address.address).toEqual("127.0.0.1")
  return new URL("http://127.0.0.1:" + address.port + "/mcp")
}

beforeEach(() => {
  for (const key of ["KSEC_HTTP_TOKEN", "KSEC_HTTP_RPM", "KSEC_HTTP_DAILY", "LAW_OC", "KSEC_DB"]) {
    vi.stubEnv(key, undefined)
  }
})

afterEach(async () => {
  vi.unstubAllEnvs()
  if (http) {
    http.closeAllConnections()
    await new Promise<void>(resolve => http!.close(() => resolve()))
    http = undefined
  }
})

test.each([undefined, "example-token"])("real SDK streamable HTTP · %s", async token => {
  vi.stubEnv("KSEC_HTTP_TOKEN", token)
  const url = await start()
  if (token) {
    for (const authorization of ["", "Bearer example-other"]) {
      expect((await fetch(url, { method: "POST", headers: { authorization } })).status).toBe(401)
    }
  }
  const client = new Client({ name: "test", version: "1" })
  const transport = new StreamableHTTPClientTransport(url, {
    requestInit: token ? { headers: { Authorization: "Bearer " + token } } : {},
  })
  try {
    await client.connect(transport)
    expect(transport.sessionId).toBeUndefined()
    expect((await client.listTools()).tools).toHaveLength(5)
    const result = await client.callTool({ name: "security_basis", arguments: { topic: "GPS" } })
    expect(JSON.stringify(result.content)).toContain("제18조")
  } finally {
    await client.close()
  }
})

test("path, method, host, origin and body checks", async () => {
  const url = await start()
  expect((await fetch(url)).status).toBe(405)
  expect((await fetch(url + "?oc=fake")).status).toBe(400)
  expect((await fetch(url.origin + "/other")).status).toBe(404)
  expect((await fetch(url, { method: "POST", headers: { Origin: "http://example.org" } })).status).toBe(403)
  expect((await fetch(url, { method: "POST", body: "x".repeat(1024 * 1024 + 1) })).status).toBe(413)
  const status = (host: string, chunk: string) => new Promise<number | undefined>((resolve, reject) => {
    const req = request(url, { method: "POST", headers: { Host: host } }, response => {
      response.resume()
      resolve(response.statusCode)
    })
    req.on("error", reject)
    req.write(chunk)
    req.end()
  })
  expect(await status("example.org", "{}")).toBe(403)
  expect(await status(url.host, "x".repeat(1024 * 1024 + 1))).toBe(413)
})

test.each(["KSEC_HTTP_RPM", "KSEC_HTTP_DAILY"])("shared quota · %s", async key => {
  vi.stubEnv(key, "1")
  const url = await start()
  expect((await fetch(url, { method: "POST", body: "[" })).status).toBe(400)
  const second = await fetch(url, { method: "POST", headers: { "X-Forwarded-For": "192.0.2.10" } })
  expect(second.status).toBe(429)
  expect(Number(second.headers.get("Retry-After"))).toBeGreaterThan(0)
})

test.each([["KSEC_HTTP_TOKEN", ""], ["KSEC_HTTP_TOKEN", "same"], ["KSEC_HTTP_RPM", "0"],
  ["KSEC_HTTP_DAILY", "invalid"]])("invalid %s=%s", async (key, value) => {
  vi.stubEnv("LAW_OC", "same")
  vi.stubEnv(key, value)
  await expect(start()).rejects.toThrow(key)
})
