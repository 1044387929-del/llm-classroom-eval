const { defineConfig } = require('@vue/cli-service')

module.exports = defineConfig({
  transpileDependencies: true,
  parallel: false,
  devServer: {
    // gzip 会缓冲整段响应，导致 SSE/流式接口在 dev 下“一次性出来”
    compress: false,
    proxy: {
      // 仅流式与模型列表走 Kamiu Agent；会话 CRUD 由 Django 提供，须走下方 /api
      '/api/agent/chat/stream': {
        target: 'http://127.0.0.1:8002',
        changeOrigin: true,
        pathRewrite: { '^/api/agent': '/api' },
        onProxyRes(proxyRes) {
          proxyRes.headers['x-accel-buffering'] = 'no'
          proxyRes.headers['cache-control'] = 'no-cache, no-transform'
        }
      },
      '/api/agent/models': {
        target: 'http://127.0.0.1:8002',
        changeOrigin: true,
        pathRewrite: { '^/api/agent': '/api' }
      },
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/media': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/manage': { target: 'http://127.0.0.1:8000', changeOrigin: true }
    }
  }
})
