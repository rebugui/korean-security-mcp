import { afterEach, beforeEach, describe, expect, it } from "vitest"
import { existsSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { readArticle } from "../src/lib/security-store.js"

const [major, minor] = process.versions.node.split(".").map(Number)
const sqliteSupported = major > 22 || (major === 22 && minor >= 13)
const title = "개인정보 보호법"
const article = "제29조"
const subject = "안전조치의무"
const heading = `${article}(${subject})`
const synced = "2026-12-31T01:02:03.123456+00:00"
const data = {
  title, article, subject, text: heading + " 모의 본문", law_effective: "20240229",
  promulgated: "20231214", url: "https://example.com/?oc=private-key",
  key: "private-key", related: [{ scope: "private metadata" }],
}

async function create(path: string, payload: string, stamp = synced) {
  const { DatabaseSync } = await import("node:sqlite")
  const db = new DatabaseSync(path)
  try {
    db.exec(`CREATE TABLE snapshot (
      title TEXT NOT NULL, article TEXT NOT NULL, payload TEXT NOT NULL, synced_at TEXT NOT NULL,
      PRIMARY KEY(title, article)
    ) WITHOUT ROWID`)
    db.prepare("INSERT INTO snapshot VALUES (?, ?, ?, ?)").run(title, article, payload, stamp)
  } finally {
    db.close()
  }
}

it("does not need node:sqlite when no snapshot is configured", async () => {
  await expect(readArticle("", title, article, subject)).resolves.toBeNull()
})

describe.skipIf(!sqliteSupported)("Python SQLite article snapshots", () => {
  let dir: string
  let path: string
  beforeEach(() => {
    dir = mkdtempSync(join(tmpdir(), "security-store-"))
    path = join(dir, "오프라인 자료.sqlite")
  })
  afterEach(() => rmSync(dir, { recursive: true, force: true }))

  it("returns only the article text, timestamp and distinct dates without modifying the snapshot", async () => {
    await create(path, JSON.stringify(data))
    const before = readFileSync(path)
    await expect(readArticle(path, title, article, subject)).resolves.toEqual({
      text: data.text, synced_at: synced, law_effective: "20240229",
      promulgated: "20231214", effective: null,
    })
    await expect(readArticle(path, title, "제29조의2", subject)).resolves.toBeNull()
    expect(readFileSync(path)).toEqual(before)
  })

  it("picks up atomic refreshes without restarting", async () => {
    await create(path, JSON.stringify(data))
    const next = join(dir, "next.sqlite")
    const text = heading + " 개정 본문"
    await readArticle(path, title, article, subject)
    await create(next, JSON.stringify({ ...data, text, effective: "20261231" }), "2026-12-31T02:00:00Z")
    renameSync(next, path)
    await expect(readArticle(path, title, article, subject)).resolves.toMatchObject({
      text, effective: "20261231", synced_at: "2026-12-31T02:00:00Z",
    })
  })

  it.each([
    { title: "다른 법률" }, { article: "제30조" }, { subject: "다른 표제" },
    { text: "다른 본문 " + data.text }, { text: heading + "  " },
    { text: "제29조의2(안전조치의무) 모의 본문" }, { law_effective: "20260229" },
    { effective: "private-key" }, { promulgated: { key: "private-key" } },
  ])("rejects mismatched identifiers, headers or invalid dates (%#)", async changes => {
    await create(path, JSON.stringify({ ...data, ...changes }))
    await expect(readArticle(path, title, article, subject)).rejects.toThrow(/^오프라인 법령 저장본.*동기화하세요\.$/)
  })

  it.each(["private-key", "2026-02-30T01:00:00Z", "2026-12-31T01:00:00+09:00"])(
    "rejects invalid or non-UTC timestamps (%#)", async stamp => {
      await create(path, JSON.stringify(data), stamp)
      await expect(readArticle(path, title, article, subject)).rejects.toThrow(/^오프라인 법령 저장본/)
    },
  )

  it("neither creates missing files nor echoes paths or corrupt record contents", async () => {
    const check = async () => {
      await expect(readArticle(path, title, article, subject)).rejects.toThrow(
        "오프라인 법령 저장본을 읽을 수 없습니다. 파일과 조문을 확인한 뒤 다시 동기화하세요.",
      )
    }
    await check()
    expect(existsSync(path)).toBe(false)
    await create(path, "private-key")
    await check()
    writeFileSync(path, "not a database")
    await check()
  })
})
