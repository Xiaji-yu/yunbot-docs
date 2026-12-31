// 延迟检查未被 Material 渲染的 Mermaid 节点，按需初始化本地 mermaid。
window.addEventListener("load", () => {
  setTimeout(() => {
    const nodes = document.querySelectorAll(".md-content .mermaid");
    if (!nodes.length || typeof mermaid === "undefined") return;
    mermaid.run({ nodes });
  }, 1500);
});
