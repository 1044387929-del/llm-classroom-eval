const { defineConfig } = require('@vue/cli-service')

module.exports = defineConfig({
  transpileDependencies: true,
  parallel: false,
  devServer: {
    // gzip 会缓冲整段响应，导致 SSE/流式接口在 dev 下“一次性出来”
    compress: false,
    // 整个 /api 必须走 Django：教师助手流式由 Django 落库后再转发 Kamiu Agent。
    // 切勿把 /api/agent/chat/stream 代理到 8002，否则浏览器直连 FastAPI，MySQL 里不会有任何消息。
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/media': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/manage': { target: 'http://127.0.0.1:8000', changeOrigin: true }
    }
  }
})
