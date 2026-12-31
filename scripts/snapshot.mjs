// Personal snapshots only. Read one public page per instrument, with no login or saved Chrome profile.
import { existsSync, linkSync, mkdtempSync, rmSync } from "node:fs"
import { dirname, join, resolve } from "node:path"
import { DatabaseSync } from "node:sqlite"
import { chromium } from "playwright-core"
import { references } from "../build/tools/security-catalog.js"
import { sourceURL } from "../build/tools/security-basis.js"
import { readArticle } from "../build/lib/security-store.js"

function dates(header) {
  const parse = s => {
    const [, y, m, d] = s.match(/(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\./)
    return y + m.padStart(2, "0") + d.padStart(2, "0")
  }
  const effective = header.match(/\[시행\s*(\d{4}\.\s*\d+\.\s*\d+\.)\s*\]/)
  if (!effective) throw new Error("시행일 확인 실패")
  const published = header.slice(effective.index + effective[0].length).match(/제[\d-]+호,\s*(\d{4}\.\s*\d+\.\s*\d+\.)/)
  return { law_effective: parse(effective[1]), promulgated: published ? parse(published[1]) : null }
}

async function capture() {
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  const pages = new Map()
  const rows = []
  try {
    for (const entry of Object.values(references)) {
      const { title, article, subject } = entry
      const url = sourceURL(entry)
      let page = pages.get(title)
      if (!page) {
        page = await browser.newPage({ locale: "ko-KR" })
        pages.set(title, page)
        await page.goto(url, { waitUntil: "domcontentloaded", timeout: 35000 })
      }
      const heading = article + "(" + subject + ")"
      const target = page.getByText(heading).first()
      const body = await target.evaluate(el => el.closest(".lawcon")?.innerText.trim(), undefined, { timeout: 18000 })
      if (new URL(page.url()).origin !== "https://www.law.go.kr" || !(await page.title()).includes(title) ||
          !body?.startsWith(heading) || !body.slice(heading.length).trim()) throw new Error(heading)
      const info = dates((await page.locator("body").innerText()).slice(0, 500))
      rows.push({ ...entry, ...info, text: body, url, related: [] })
      console.log(title, article, info.law_effective)
    }
    return rows
  } finally {
    await browser.close()
  }
}

async function save(target, rows) {
  const dir = mkdtempSync(join(dirname(target), ".ksec-"))
  const file = join(dir, "articles.sqlite")
  const stamp = new Date().toISOString()
  try {
    const db = new DatabaseSync(file)
    try {
      db.exec("CREATE TABLE snapshot (title TEXT NOT NULL, article TEXT NOT NULL, payload TEXT NOT NULL, synced_at TEXT NOT NULL, PRIMARY KEY(title, article)) WITHOUT ROWID")
      const insert = db.prepare("INSERT INTO snapshot VALUES (?, ?, ?, ?)")
      for (const row of rows) insert.run(row.title, row.article, JSON.stringify(row), stamp)
    } finally {
      db.close()
    }
    for (const { title, article, subject } of Object.values(references)) {
      if (!await readArticle(file, title, article, subject)) throw new Error(article)
    }
    // Publish a fully checked file without replacing any existing user file.
    linkSync(file, target)
    console.log("저장 완료", rows.length, stamp)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
}

const target = resolve(process.argv[2] || "articles.sqlite")
if (existsSync(target)) {
  console.error("기존 파일을 유지합니다. 다른 경로를 지정하세요.")
  process.exitCode = 1
} else {
  try {
    await save(target, await capture())
  } catch {
    console.error("저장하지 못했습니다. Chrome 설치, 네트워크, 공식 조문과 저장 경로를 확인하세요.")
    process.exitCode = 1
  }
}
