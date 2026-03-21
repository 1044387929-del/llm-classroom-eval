const { defineConfig } = require('@vue/cli-service')

module.exports = defineConfig({
  transpileDependencies: true,
  parallel: false,
  devServer: {
    // gzip 会缓冲整段响应，导致 SSE/流式接口在 dev 下“一次性出来”
    compress: false,
    proxy: {
      '/api/agent': {
        target: 'http://127.0.0.1:8002',
        changeOrigin: true,
        pathRewrite: { '^/api/agent': '/api' },
        // 降低 dev 代理对流式响应的缓冲（仍建议生产用 Nginx/Django 正确转发）
        onProxyRes(proxyRes) {
          proxyRes.headers['x-accel-buffering'] = 'no'
          proxyRes.headers['cache-control'] = 'no-cache, no-transform'
        }
      },
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/media': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/manage': { target: 'http://127.0.0.1:8000', changeOrigin: true }
    }
  }
})
