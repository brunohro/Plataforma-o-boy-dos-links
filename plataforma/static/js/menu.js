document.addEventListener('DOMContentLoaded', function () {
    var openBtn  = document.getElementById('mobileMenuButton');
    var closeBtn = document.getElementById('closeMobileMenuButton');
    var menu     = document.getElementById('mobileMenu');
    var overlay  = document.getElementById('mobileMenuOverlay');

    if (!openBtn || !menu) return;

    function abrir() {
        menu.classList.add('active');
        if (overlay) overlay.classList.add('active');
        document.body.classList.add('menu-open');
        openBtn.setAttribute('aria-expanded', 'true');
    }

    function fechar() {
        menu.classList.remove('active');
        if (overlay) overlay.classList.remove('active');
        document.body.classList.remove('menu-open');
        openBtn.setAttribute('aria-expanded', 'false');
    }

    openBtn.addEventListener('click', abrir);
    if (closeBtn) closeBtn.addEventListener('click', fechar);
    if (overlay) overlay.addEventListener('click', fechar);

    // Fecha com a tecla Esc
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') fechar();
    });

    // Fecha ao clicar em algum link do menu
    menu.querySelectorAll('a').forEach(function (link) {
        link.addEventListener('click', fechar);
    });
});