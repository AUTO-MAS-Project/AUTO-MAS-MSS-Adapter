import assert from 'node:assert/strict'
import test from 'node:test'

test('本地任务图片走项目更新插件的资源入口，保留面板服务地址与原始查询参数', async () => {
  globalThis.document = {
    currentScript: { src: 'https://mas.example:8443/api/plugin/mss_adapter/ui/revision/user.js' },
    baseURI: 'https://editor.example/',
  }
  try {
    const { queueImageUrl } = await import('../src/features/queue/queueImageUrl.ts')
    const root = String.raw`C:\项目&目录\project #1`
    const asset = path => queueImageUrl(path, root)
    const url = new URL(asset(String.raw`{PROJECT_DIR}\icons\收取 & 保存#1.png`))
    assert.equal(url.origin, 'https://mas.example:8443')
    assert.equal(url.pathname, '/api/plugin/maafw_project_update/maafw/asset')
    assert.deepEqual(Object.fromEntries(url.searchParams), { root, path: 'icons/收取 & 保存#1.png' })
    assert.equal(asset('../outside.png'), '')
    assert.equal(asset('https://cdn.example/icon.png'), 'https://cdn.example/icon.png')
  } finally {
    delete globalThis.document
  }
})
