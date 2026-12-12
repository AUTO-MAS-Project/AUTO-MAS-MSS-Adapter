// 面板脚本与项目图片 API 由同一个宿主后端提供。
const panelScript = document.currentScript as HTMLScriptElement | null
const backend = panelScript?.src || document.baseURI

export function queueImageUrl(rawPath: string | null | undefined, root: string) {
  const path = rawPath?.trim()
  if (!path) return ''
  if (/^(https?:\/\/|data:image\/[\w.+-]+[;,])/i.test(path)) return path
  if (/^[\\/]{2}/.test(path)) return ''

  const relative = path.replace(/\\/g, '/').replace(/^\$?\{PROJECT_DIR\}/, '')
    .replace(/^\/+/, '').replace(/^\.\/+/, '')
  if (!relative || relative.includes(':') || relative.split('/').includes('..')) return ''

  const url = new URL('/api/plugin/maafw_project_update/maafw/asset', backend)
  url.search = new URLSearchParams({ root, path: relative }).toString()
  return url.href
}
