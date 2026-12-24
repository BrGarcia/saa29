/* Carregado no início de toda tela de manuais.
 *
 * Marca a página que está num dos lados da tela lado a lado antes de ela aparecer, para o
 * cabeçalho do SAA29 não piscar (manuais.css), aplica o tema escolhido e atende o botão
 * "Voltar".
 */
(() => {
  "use strict";
  try {
    const tema = localStorage.getItem("saa29_theme");
    if (tema) document.documentElement.dataset.theme = tema;
  } catch {
    /* sem armazenamento: tema claro */
  }
  if (window.parent !== window) document.documentElement.classList.add("em-lado");
  document.addEventListener("click", (e) => {
    if (e.target instanceof Element && e.target.closest("[data-voltar]")) history.back();
  });
})();
