document.addEventListener('DOMContentLoaded', () => {

    const adminNavigation = document.querySelector('.admin-navigation');
    const adminToggle = document.querySelector('.admin-toggle');

    if (adminNavigation && adminToggle) {
        adminToggle.addEventListener('click', () => {
            adminNavigation.classList.toggle('active');
        });
    }

    const filtro = document.getElementById('painel-filtro');

    if (filtro) {
        const seletor = filtro.querySelector('#filtro-periodo');
        const campos = filtro.querySelectorAll('[data-periodo-campo]');

        function mostrarCampo() {
            campos.forEach((campo) => {
                campo.hidden = campo.dataset.periodoCampo !== seletor.value;
            });
        }

        seletor.addEventListener('change', () => {
            mostrarCampo();

            if (!['dia', 'mes', 'ano'].includes(seletor.value)) {
                filtro.submit();
            }
        });

        campos.forEach((campo) => {
            const entrada = campo.querySelector('input, select');
            if (entrada) {
                entrada.addEventListener('change', () => {
                    if (entrada.value) {
                        filtro.submit();
                    }
                });
            }
        });

        mostrarCampo();
    }
});
