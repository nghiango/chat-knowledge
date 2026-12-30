// Loaded as a classic script in an opaque-origin sandbox.
window.addEventListener('message', async event => {
  if (event.source !== parent || typeof event.data !== 'string') return
  try {
    mermaid.initialize({
      startOnLoad: false, securityLevel: 'strict', suppressErrorRendering: true,
      htmlLabels: false, maxTextSize: 20000, maxEdges: 300
    })
    const { svg } = await mermaid.render('chart', event.data)
    const main = document.querySelector('main')
    main.innerHTML = svg
    new ResizeObserver(() => {
      parent.postMessage({ height: Math.ceil(main.getBoundingClientRect().height) }, '*')
    }).observe(main)
  } catch {
    parent.postMessage({ failed: true }, '*')
  }
}, { once: true })
