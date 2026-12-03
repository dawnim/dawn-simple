// Check the published HTML, then exercise the VitePress language menu in Chromium.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const root = fileURLToPath(new URL('../', import.meta.url))
const state = JSON.parse(readFileSync(resolve(root, 'tools/docs-upstream.json')))
const projects = Object.keys(state)
const sections = { 'laravel-go': 'Laravel Go', 'laravel-rust': 'Laravel Rust', 'laravel-php': 'Laravel PHP', goravel: 'Goravel' }
const pages = {}
const changed = process.env.DOCS_DIFF_BASE ? execFileSync('git', ['diff', '--name-only', '-z', process.env.DOCS_DIFF_BASE, 'HEAD', '--', 'docs'], { cwd: root, encoding: 'utf8' }).split('\0') : []
const samples = new Set(process.argv.slice(2))
for (const name of projects) {
  let order
  for (const locale of ['', 'en/']) {
    const folder = resolve(root, 'docs', locale + name)
    const articles = readdirSync(folder, { recursive: true }).filter(p => p.endsWith('.md') && p !== 'index.md').sort()
    const catalog = readFileSync(resolve(folder, 'index.md'), 'utf8')
    const links = [...catalog.matchAll(/^(?:-|\|) \[[^\]]+\]\(([^)]+\.md)\)/gm)].map(m => m[1])
    assert.deepEqual([...new Set(links)].sort(), articles, locale + name + ' 目录与正文不一致')
    if (locale) {
      assert.deepEqual(articles, pages[name], name + ' 缺少对应语言')
      assert.deepEqual(links, order, name + ' 双语目录顺序不同')
    }
    order = links
    pages[name] = articles
  }
  const modified = changed.map(p => p.replace(/^docs\/(?:en\/)?/, '')).find(p => p.startsWith(name + '/') && pages[name].includes(p.slice(name.length + 1)))
  const typical = name === 'goravel' ? 'orm/relationships.md' : 'installation.md'
  samples.add((modified || name + '/' + (pages[name].includes(typical) ? typical : pages[name][0])).replace(/\.md$/, '.html'))
}
for (const name of projects.filter(name => state[name].reviewed)) {
  const reviewed = state[name].reviewed
  const translations = [...pages[name], 'index.md'].sort()
  assert.deepEqual(Object.keys(reviewed).sort(), translations, name + ' 译文复核记录与正文不一致')
  for (const p of translations) {
    const bytes = readFileSync(resolve(root, 'docs/en', name, p))
    assert.equal(createHash('sha256').update(bytes).digest('hex'), reviewed[p], name + ' 译文待复核：' + p)
  }
}

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined })
try {
  for (const [base, dir] of [['/docs/', 'public/docs'], ['/dawn-simple/', 'docs/.vitepress/dist']]) {
    const host = 'https://docs.test'
    const output = resolve(root, dir)
    const context = await browser.newContext({ viewport: { width: 1440, height: 960 }, locale: 'zh-CN', reducedMotion: 'reduce' })
    const page = await context.newPage()
    const ids = new Map()
    const headings = new Map()
    const titles = new Map()
    const references = []
    for (const name of projects) {
      for (const locale of ['', 'en/']) {
        for (const p of ['index.md', ...pages[name]]) {
          const suffix = (name + '/' + p).replace(/\/index\.md$/, '/').replace(/\.md$/, '.html')
          const url = base + locale + suffix
          const file = resolve(output, locale + name, p.replace(/\.md$/, '.html'))
          const html = await page.evaluate(source => {
            const doc = new DOMParser().parseFromString(source, 'text/html')
            const body = doc.querySelector('main .vp-doc')
            return {
              lang: doc.documentElement.lang,
              title: doc.title,
              heading: body?.querySelector('h1')?.textContent.trim(),
              alternate: doc.querySelector('.VPNavBarTranslations a')?.getAttribute('href'),
              ids: [...doc.querySelectorAll('[id], a[name]')].flatMap(el => [el.id, el.getAttribute('name')]),
              refs: [...body.querySelectorAll('a[href],img[src]')].map(el => el.getAttribute('href') ?? el.getAttribute('src'))
            }
          }, readFileSync(file, 'utf8'))
          assert.ok(html.heading, url + ' 缺少标题')
          assert.equal(html.lang, locale ? 'en' : 'zh-CN', url)
          assert.equal(html.alternate, base + (locale ? '' : 'en/') + suffix, url + ' 语言菜单目标错误')
          const suffixTitle = p === 'index.md' ? ' | Dawn' : ' | ' + sections[name] + ' | Dawn'
          assert.ok(html.title.endsWith(suffixTitle), url + ' 标题错误：' + html.title)
          titles.set(url, html.title)
          headings.set(url, html.heading)
          ids.set(url, new Set(html.ids))
          for (const ref of html.refs) references.push([url, ref])
        }
      }
    }
    for (const [source, ref] of references) {
      const target = new URL(ref, host + source)
      if (target.origin !== host) continue
      const path = decodeURIComponent(target.pathname)
      assert.ok(path.startsWith(base), source + ' → ' + ref)
      const file = resolve(output, path.slice(base.length) + (path.endsWith('/') ? 'index.html' : ''))
      assert.ok(existsSync(file) && statSync(file).isFile(), source + ' → ' + ref)
      if (target.hash && ids.has(path))
        assert.ok(ids.get(path).has(decodeURIComponent(target.hash.slice(1))), source + ' → ' + ref)
    }

    await context.route('**/*', async route => {
      const url = new URL(route.request().url())
      if (url.origin !== host) return route.abort()
      const path = decodeURIComponent(url.pathname)
      const file = resolve(output, path.slice(base.length) + (path.endsWith('/') ? 'index.html' : ''))
      if (!path.startsWith(base) || !file.startsWith(output + '/') || !existsSync(file)) return route.fulfill({ status: 404 })
      await route.fulfill({ path: file })
    })
    for (const article of samples) {
      await page.goto(host + base + article)
      await page.waitForFunction(() => !!document.querySelector('#app')?.__vue_app__)
      for (const [locale, lang] of [['en/', 'en'], ['', 'zh-CN']]) {
        const target = host + base + locale + article
        const menu = page.locator('.VPNavBarTranslations')
        await menu.locator('button').click()
        await menu.getByRole('link', { name: locale ? 'English' : '简体中文' }).click()
        await page.waitForURL(target)
        await page.waitForFunction(({ lang, title }) =>
          document.documentElement.lang === lang && document.querySelector('main h1')?.textContent.trim() === title,
        { lang, title: headings.get(base + locale + article) })
        await page.reload()
        await page.waitForFunction(() => !!document.querySelector('#app')?.__vue_app__)
        assert.equal(await page.locator('html').getAttribute('lang'), lang)
        assert.equal((await page.locator('main h1').textContent()).trim(), headings.get(base + locale + article))
        assert.equal(page.url(), target)
        assert.equal(await page.title(), titles.get(base + locale + article))
        if (article.startsWith('laravel-rust/')) {
          const nav = page.locator('.VPNavBarMenuLink')
          assert.deepEqual(await nav.allTextContents(), ['dawn-admin', locale ? 'Best practices' : '最佳实践', 'Laravel Go', 'Laravel Rust', 'Laravel PHP', 'Goravel', 'PrismGo'])
          assert.equal(await nav.filter({ hasText: 'Laravel Rust' }).getAttribute('href'), base + locale + 'laravel-rust/')
          assert.equal(await nav.filter({ hasText: 'Laravel PHP' }).getAttribute('href'), base + locale + 'laravel-php/')
        }
      }
    }
    console.log(base, ids.size + ' 个页面通过配对、语言菜单与正文链接检查，浏览器双向切换通过')
    await context.close()
  }
} finally {
  await browser.close()
}
