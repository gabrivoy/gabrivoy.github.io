const root = document.documentElement
try {
  if (localStorage.getItem("gg-theme") === "light") root.dataset.theme = "light"
} catch {}

document.addEventListener("DOMContentLoaded", () => {
  const button = document.querySelector("button[data-dark]")
  function update() {
    const dark = root.dataset.theme === "dark"
    button.textContent = dark ? "☀" : "☾"
    button.title = dark ? button.dataset.light : button.dataset.dark
    button.setAttribute("aria-label", button.title)
    document.querySelector('meta[name="theme-color"]').content = dark ? "#20241f" : "#f5f2e9"
  }
  update()
  button.hidden = false
  button.onclick = () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark"
    update()
    try { localStorage.setItem("gg-theme", root.dataset.theme) } catch {}
  }
})
