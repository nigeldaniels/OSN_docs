import { readdirSync } from 'node:fs'
import { join } from 'node:path'
import { expect, it } from 'vitest'
import navigation from '../content/docs/meta.json'

it('lists each top-level guide exactly once in the sidebar', () => {
  // Search and the text exports include pages even when omitted from meta.json.
  const pages = readdirSync(join(process.cwd(), 'content/docs'))
    .filter(file => file.endsWith('.mdx'))
    .map(file => file.slice(0, -4))
  const guides = navigation.pages.filter(entry => !entry.startsWith('---'))

  expect(guides.sort()).toEqual(pages.sort())
})
