
document.addEventListener("DOMContentLoaded", () => {
    const flashContainer = document.querySelector(
        ".flash-container.flash-border"
    );

    if (!flashContainer) return;

    let angle = 0;
    let previousTime = 0;

    const speed = 90; // Graus por segundo

    function animateBorder(timestamp) {
        if (!previousTime) previousTime = timestamp;

        const delta = timestamp - previousTime;
        previousTime = timestamp;

        angle = (angle + speed * delta / 1000) % 360;

        flashContainer.style.setProperty(
            "--border-angle",
            `${angle}deg`
        );

        requestAnimationFrame(animateBorder);
    }

    requestAnimationFrame(animateBorder);
});
