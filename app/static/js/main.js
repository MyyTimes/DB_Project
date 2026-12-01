// FaberSQL small helpers. No framework, no build step.

// Ask before destructive actions:
//   <form method="post" action="..." data-confirm="Delete this session?"> ... </form>
document.addEventListener("submit", (event) => {
    const form = event.target;
    const message = form.dataset.confirm;
    if (message && !window.confirm(message)) {
        event.preventDefault();
    }
});

// Prevent double submits (e.g. booking twice by double-clicking "Book"):
// every submit button is disabled once its form is sent.
document.addEventListener("submit", (event) => {
    if (event.defaultPrevented) return;
    event.target.querySelectorAll("button[type=submit]").forEach((button) => {
        button.disabled = true;
    });
});
