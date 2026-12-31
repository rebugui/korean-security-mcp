#!/usr/bin/env node
import { parseArgs } from "node:util"
import { statSync } from "node:fs"
import { Server } from "@modelcontextprotocol/sdk/server/index.js"
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js"
import { registerTools } from "./tool-registry.js"
import { VERSION } from "./version.js"

function createServer(key: string) {
  const server = new Server({ name: "korean-security-mcp", version: VERSION }, {
    capabilities: { tools: {} },
    instructions: "한국 정보보호 질문은 security_basis로 시작하세요. 공식 조문과 해설을 구분하고, 저장본은 확인 시각을 명시하세요. 빈 결과는 미확인입니다. 단말 접근권한과 위치 수집 동의를 구분하세요.",
  })
  registerTools(server, key)
  return server
}

async function main() {
  const { values } = parseArgs({ options: {
    security: { type: "boolean" }, // early clients passed --security
    offline: { type: "string" },
    http: { type: "boolean" },
    port: { type: "string" },
  } })
  const path = values.offline ?? process.env.KSEC_DB
  if (path !== undefined) {
    if (!path || !statSync(path, { throwIfNoEntry: false })?.isFile()) {
      throw new Error("오프라인 SQLite 파일을 확인하세요.")
    }
    process.env.KSEC_DB = path
  }
  const key = path ? "" : process.env.LAW_OC?.trim() ?? ""
  if (values.http) {
    const port = values.port ?? "8000"
    if (!/^[1-9]\d{0,4}$/.test(port) || Number(port) > 65535) throw new Error("잘못된 포트")
    if (key && !process.env.KSEC_HTTP_TOKEN) throw new Error("인증된 HTTP 조회는 별도 토큰 필요")
    const { listenHttp } = await import("./http.js")
    await listenHttp(() => createServer(key), Number(port))
    console.error("Korean Security MCP · http://127.0.0.1:" + port + "/mcp")
  } else {
    if (values.port !== undefined) throw new Error("--port는 --http 전용입니다.")
    await createServer(key).connect(new StdioServerTransport())
  }
}

console.log = console.info = console.debug = console.error
main().catch(() => {
  console.error("실행 설정을 확인하세요. 사용법: korean-security-mcp [--offline articles.sqlite] [--http --port 8000]")
  console.error("HTTP에서 LAW_OC를 사용하려면 별도의 KSEC_HTTP_TOKEN을 설정하세요.")
  process.exitCode = 1
})
