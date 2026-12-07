
document.addEventListener("DOMContentLoaded", () => {
    const carousel = document.querySelector(".categories-carousel");
    const links = carousel?.querySelector(".categories-links");

    if (!carousel || !links) return;

    // Duplica os links para criar o efeito infinito
    if (!links.dataset.cloned) {
        links.innerHTML += links.innerHTML;
        links.dataset.cloned = "true";
    }

    const speed = 25;

    let paused = false;
    let lastTime = 0;
    let resumeTimeout;

    function animate(timestamp) {
        if (!lastTime) lastTime = timestamp;

        const delta = timestamp - lastTime;
        lastTime = timestamp;

        if (!paused) {
            carousel.scrollLeft += (speed * delta) / 1000;

            // Reinicia exatamente na metade do conteúdo
            const halfWidth = links.scrollWidth / 2;

            if (carousel.scrollLeft >= halfWidth) {
                carousel.scrollLeft -= halfWidth;
            }
        }

        requestAnimationFrame(animate);
    }

    function pause() {
        paused = true;
        clearTimeout(resumeTimeout);
    }

    function resume() {
        clearTimeout(resumeTimeout);

        resumeTimeout = setTimeout(() => {
            paused = false;
            lastTime = 0;
        }, 2000);
    }

    carousel.addEventListener("mouseenter", pause);
    carousel.addEventListener("mouseleave", resume);

    carousel.addEventListener("touchstart", pause);
    carousel.addEventListener("touchend", resume);

    carousel.addEventListener("wheel", pause);

    requestAnimationFrame(animate);
});
