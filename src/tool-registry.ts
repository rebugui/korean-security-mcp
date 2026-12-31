/**
 * MCP 도구 레지스트리
 * Korean Law MCP 4.15.75의 요청 검증과 실행 제한을 유지한다.
 */

import { createSecurityBasis } from "./tools/security-basis.js"
import { checkToolInput } from "./lib/agency-input.js"
import { Server } from "@modelcontextprotocol/sdk/server/index.js"
import { CallToolRequestSchema, ListToolsRequestSchema } from "@modelcontextprotocol/sdk/types.js"
import { z } from "zod"
import { LawApiClient } from "./lib/api-client.js"
import type { McpTool } from "./lib/types.js"
import { formatToolError } from "./lib/errors.js"
import { maskToolText } from "./lib/tool-output.js"
import { RequestExecutionBudget, readExecutionLimits, type ExecutionLimits } from "./lib/execution-limits.js"
import { truncateResponse } from "./lib/schemas.js"
import { getRequestSignal, runWithRequestContext, throwIfRequestCancelled } from "./lib/session-state.js"
import { getLawText, GetLawTextSchema } from "./tools/law-text.js"
import { getAdminRule, GetAdminRuleSchema } from "./tools/admin-rule.js"
import { compareOldNew, CompareOldNewSchema } from "./tools/comparison.js"
import { verifyCitations, VerifyCitationsSchema } from "./tools/verify-citations.js"

const onlineTools: McpTool[] = [
  {
    name: "get_law_text", schema: GetLawTextSchema, handler: getLawText,
    description: "법령명(lawName)과 조문 번호(jo) 등으로 법제처 원문을 조회합니다.",
  },
  {
    name: "get_admin_rule", schema: GetAdminRuleSchema, handler: getAdminRule,
    description: "행정규칙 일련번호(id)로 고시 전문이나 지정 조문(jo)을 조회합니다.",
  },
  {
    name: "compare_old_new", schema: CompareOldNewSchema, handler: compareOldNew,
    description: "법령명이나 법령 ID 등으로 법제처 신구조문대비표를 조회합니다.",
  },
  {
    name: "verify_citations", schema: VerifyCitationsSchema, handler: verifyCitations,
    description: "텍스트에 포함된 조문 인용을 법제처 자료와 대조합니다. 개인 식별 정보는 제거하세요.",
  },
]

/**
 * 인자 문자열 길이 상한. 스키마 대부분에 .max() 가 없어 100KB 인자가 그대로 정규식에
 * 들어갔고, 공백·쉼표·숫자 반복만으로 이벤트 루프가 12~24초 멈췄다(2026-09-23 리뷰 C1~C4,
 * 실측: get_annexes lawName 10만 자 19.3초, legal_research document_review 11.9초).
 * 본문을 받는 `text` 만 5만 자, 나머지는 2천 자(체인 query 의 기존 상한 #121 과 같다).
 * execute_tool 의 params 처럼 중첩된 인자도 본다.
 */
export const MAX_ARG_CHARS = 2_000
export const MAX_TEXT_ARG_CHARS = 50_000
/**
 * 조문·별표 번호류는 정상값이 수십 자다. buildJO(LexDiff, 수정 금지)의 정규식이 숫자 연속에
 * O(n²) 라 2천 자에서도 1회 94ms 였고, articles 배열로 여러 번 부르면 수 초가 된다(2026-09-23 독립 리뷰).
 */
export const MAX_SHORT_ARG_CHARS = 100
/** 조문 본문을 받는 인자 — 본문(text)과 같은 상한. 대비표의 현행 원문(currentText)도 조문 전체다 */
const LONG_ARG_KEYS = new Set(["text", "currentText"])
const SHORT_ARG_KEYS = new Set(["jo", "articles", "annexNo", "bylSeq", "hang", "ho", "mok"])

export function findOversizedArg(value: unknown, key = "", depth = 0): string | null {
  if (typeof value === "string") {
    const limit = LONG_ARG_KEYS.has(key) ? MAX_TEXT_ARG_CHARS : SHORT_ARG_KEYS.has(key) ? MAX_SHORT_ARG_CHARS : MAX_ARG_CHARS
    return value.length > limit ? `${key || "인자"} ${value.length}자 (상한 ${limit}자)` : null
  }
  if (depth >= 5 || value === null || typeof value !== "object") return null
  const entries: Array<[string, unknown]> = Array.isArray(value) ? value.map(v => [key, v]) : Object.entries(value)
  for (const [k, v] of entries) {
    const hit = findOversizedArg(v, k, depth + 1)
    if (hit) return hit
  }
  return null
}

/** 출력 최종 게이트: 키 마스킹 → 길이 절단 (마스킹이 길이를 늘리지 않으므로 이 순서가 안전) */
function finalizeText(text: string, maxChars: number, args?: Record<string, unknown>): string {
  return truncateResponse(maskToolText(text, args), maxChars)
}

function fail(text: string) {
  return { isError: true, content: [{ type: "text" as const, text }] }
}

export function registerTools(server: Server, key: string, limits: ExecutionLimits = readExecutionLimits()) {
  const api = new LawApiClient({ apiKey: key })
  const securityBasis = createSecurityBasis(Boolean(key))
  const tools = [securityBasis, ...onlineTools]
  const listed = tools.map(tool => {
    const schema = z.toJSONSchema(tool.schema, { io: "input" })
    const properties = { ...schema.properties }
    delete properties.apiKey
    const online = tool !== securityBasis
    return {
      name: tool.name,
      description: tool.description + (online ? " 서버의 LAW_OC가 필요합니다." : ""),
      inputSchema: { type: "object" as const, properties, required: schema.required ?? [], additionalProperties: false },
      annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: online },
    }
  })
  server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools: listed }))
  server.setRequestHandler(CallToolRequestSchema, async (request, extra) => {
    const budget = new RequestExecutionBudget(limits)
    return runWithRequestContext({ budget, signal: extra.signal }, async () => {
      const { name, arguments: args = {} } = request.params
      const tool = tools.find(t => t.name === name)
      const spec = listed.find(t => t.name === name)
      if (!tool || !spec) return fail("등록되지 않은 도구입니다.")
      if (Object.keys(args).some(k => !Object.prototype.hasOwnProperty.call(spec.inputSchema.properties, k))) {
        return fail("지원하는 인자만 입력하세요. 인증키는 서버 환경에서 설정합니다.")
      }
      if (tool !== securityBasis && !key) {
        return fail(process.env.KSEC_DB
          ? "오프라인 모드입니다. security_basis에 include_text=true를 지정하세요."
          : "실시간 조회에는 서버의 LAW_OC가 필요합니다. security_basis는 키 없이 사용할 수 있습니다.")
      }
      try {
        throwIfRequestCancelled()
        const oversized = findOversizedArg(args)
        if (oversized) return fail("입력 길이를 줄여주세요.")
        const parsed = tool.schema.safeParse(args)
        if (!parsed.success) return fail("도구 설명의 필수 입력과 형식을 확인하세요.")
        checkToolInput(name, parsed.data)
        const result = await tool.handler(api, parsed.data)
        throwIfRequestCancelled()
        const text = result.content.map(item => item.text).join("\n")
        if (tool === securityBasis && text.length > limits.maxToolResponseChars) {
          return fail("결과가 너무 깁니다. 조문을 하나씩 조회하거나 include_text를 끄세요.")
        }
        return {
          content: [{ type: "text" as const, text: finalizeText(text, limits.maxToolResponseChars, args) }],
          isError: result.isError,
          ...(result._meta ? { _meta: result._meta } : {}),
        }
      } catch (error) {
        if (getRequestSignal()?.aborted) throw error
        if (tool === securityBasis) return fail("저장본을 읽을 수 없습니다. 조문과 동기화 상태를 확인하세요.")
        const message = formatToolError(error, name).content.map(c => c.text).join("\n")
        return fail(finalizeText(message, limits.maxToolResponseChars, args))
      }
    })
  })
}
