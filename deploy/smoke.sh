#!/usr/bin/env bash
# Run the actual production image under the same restrictions as the docs pod.
set -euo pipefail

container=$(docker run -d --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --memory 256m "${DOCS_IMAGE:?Set DOCS_IMAGE to the built image}")
trap 'docker rm -f "$container" >/dev/null' EXIT
trap 'docker logs --tail 25 "$container" >&2' ERR

docker exec -i "$container" node --input-type=module <<'JS'
import assert from 'node:assert/strict'
import { setTimeout as delay } from 'node:timers/promises'

const base = 'http://127.0.0.1:3000'
const host = 'https://docs.opensettlenet.svog.net'
assert.equal(process.getuid(), 1000)

async function get(path) {
  const response = await fetch(base + path, { signal: AbortSignal.timeout(8000) })
  assert.equal(response.status, 200, path)
  return response
}

for (let retry = 0; retry < 30; retry++) {
  try {
    await (await get('/docs')).text()
    break
  } catch (error) {
    if (retry === 29 || error.cause?.code !== 'ECONNREFUSED') throw error
    await delay(500)
  }
}

const page = await (await get('/docs/quickstart')).text()
assert.ok(page.includes(host + '/api/og'))
const css = page.match(/href="(\/_next\/static\/[^"]+\.css)"/)
assert.ok(css, 'Missing stylesheet')
assert.match((await get(css[1])).headers.get('content-type'), /^text\/css/)
for (const path of ['/opensettlenet.png', '/api/og?title=Introduction']) {
  assert.equal((await get(path)).headers.get('content-type'), 'image/png')
}
const results = await (await get('/api/search?query=wallet')).json()
assert.ok(results.some(result => result.url.startsWith('/docs/quickstart')))
const index = await (await get('/llms.txt')).text()
assert.ok(index.includes(host + '/docs/quickstart'))
const full = await (await get('/llms-full.txt')).text()
assert.ok(full.includes('uv run tools/create_wallet.py'))
console.log('Verified pages, CSS, logo, sharing image, search and both text exports.')
JS
