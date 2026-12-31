/** Read one article from korean_security_mcp.store's atomic SQLite snapshot. */
type StoredArticle = {
  text: string
  synced_at: string
  law_effective: string | null
  promulgated: string | null
  effective: string | null
}

function dateField(value: unknown): string | null {
  if (value == null) return null
  if (typeof value !== "string" || !/^\d{8}$/.test(value)) throw new Error()
  const iso = value.slice(0, 4) + "-" + value.slice(4, 6) + "-" + value.slice(6)
  if (value.startsWith("0000") || new Date(iso).toISOString().slice(0, 10) !== iso) throw new Error()
  return value
}

function timestamp(value: unknown): string {
  // Python datetime.now(UTC).isoformat() includes up to six fractional digits.
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(value)) {
    throw new Error()
  }
  dateField(value.slice(0, 10).replace(/-/g, ""))
  return value
}

export async function readArticle(
  path: string,
  title: string,
  article: string,
  subject: string,
): Promise<StoredArticle | null> {
  if (!path || !article) return null
  const { DatabaseSync } = await import("node:sqlite").catch(() => {
    throw new Error("오프라인 조문 조회에는 node:sqlite를 지원하는 Node.js 22.13 이상이 필요합니다.")
  })

  try {
    // Reopen on every call so a newly replaced snapshot is visible immediately.
    const db = new DatabaseSync(path, { readOnly: true })
    try {
      const row = db.prepare(
        "SELECT payload, synced_at FROM snapshot WHERE title = ? AND article = ?",
      ).get(title, article)
      if (!row) return null
      if (typeof row.payload !== "string") throw new Error()
      const data = JSON.parse(row.payload)
      const heading = `${article}(${subject})`
      if (data.title !== title || data.article !== article || data.subject !== subject ||
          typeof data.text !== "string" || !data.text.startsWith(heading) ||
          !data.text.slice(heading.length).trim()) {
        throw new Error()
      }
      // Do not return the original record, paths, reference URLs or other metadata.
      return {
        text: data.text,
        synced_at: timestamp(row.synced_at),
        law_effective: dateField(data.law_effective),
        promulgated: dateField(data.promulgated),
        effective: dateField(data.effective),
      }
    } finally {
      db.close()
    }
  } catch {
    throw new Error("오프라인 법령 저장본을 읽을 수 없습니다. 파일과 조문을 확인한 뒤 다시 동기화하세요.")
  }
}
