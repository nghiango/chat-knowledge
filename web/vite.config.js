export default {
  server: {
    host: '127.0.0.1',
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:' + (process.env.API_PORT || '8080'),
        changeOrigin: false
      }
    }
  }
}
