const { defineConfig } = require('@vue/cli-service')

module.exports = defineConfig({
  transpileDependencies: true,
  parallel: false,
  devServer: {
    // gzip 会缓冲整段响应，导致 SSE/流式接口在 dev 下“一次性出来”
    compress: false,
    // 使用数组且按顺序匹配：仅 /api/agent/chat/stream 与 /api/agent/models 走 Agent(8002)。
    // 会话在 /api/chat/sessions/（Django），勿将整段 /api/agent 代理到 8002。
    proxy: [
      {
        context: ['/api/agent/chat/stream'],
        target: 'http://127.0.0.1:8002',
        changeOrigin: true,
        pathRewrite: { '^/api/agent': '/api' },
        onProxyRes(proxyRes) {
          proxyRes.headers['x-accel-buffering'] = 'no'
          proxyRes.headers['cache-control'] = 'no-cache, no-transform'
        }
      },
      {
        context: ['/api/agent/models'],
        target: 'http://127.0.0.1:8002',
        changeOrigin: true,
        pathRewrite: { '^/api/agent': '/api' }
      },
      { context: ['/api'], target: 'http://127.0.0.1:8000', changeOrigin: true },
      { context: ['/media'], target: 'http://127.0.0.1:8000', changeOrigin: true },
      { context: ['/manage'], target: 'http://127.0.0.1:8000', changeOrigin: true }
    ]
  }
})
