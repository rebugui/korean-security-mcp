#!/usr/bin/env node
import { parseArgs } from "node:util"
import { statSync } from "node:fs"
import { Server } from "@modelcontextprotocol/sdk/server/index.js"
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js"
import { registerTools } from "./tool-registry.js"
import { VERSION } from "./version.js"

async function main() {
  const { values } = parseArgs({ options: {
    security: { type: "boolean" }, // also accept the preview's --security
    offline: { type: "string" },
  } })
  const path = values.offline ?? process.env.KSEC_DB
  if (path !== undefined) {
    if (!path || !statSync(path, { throwIfNoEntry: false })?.isFile()) {
      throw new Error("오프라인 SQLite 파일을 확인하세요.")
    }
    process.env.KSEC_DB = path
  }
  const server = new Server({ name: "korean-security-mcp", version: VERSION }, {
    capabilities: { tools: {} },
    instructions: "한국 정보보호 질문은 security_basis로 시작하세요. 공식 조문과 해설을 구분하고, 저장본은 확인 시각을 명시하세요. 빈 결과는 미확인입니다. 단말 접근권한과 위치 수집 동의를 구분하세요.",
  })
  registerTools(server, path ? "" : process.env.LAW_OC?.trim() ?? "")
  await server.connect(new StdioServerTransport())
}

console.log = console.info = console.debug = console.error
main().catch(() => {
  console.error("실행 설정을 확인하세요. 사용법: korean-security-mcp [--offline articles.sqlite]")
  process.exitCode = 1
})
