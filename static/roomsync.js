document.documentElement.classList.add("js");
const menu = document.querySelector(".menu");
const navigation = document.querySelector("#main-nav");
menu?.addEventListener("click", () => {
    const open = navigation.classList.toggle("open");
    menu.setAttribute("aria-expanded", String(open));
});

for (const form of document.querySelectorAll("form[data-confirm], form[data-loading]")) {
    form.addEventListener("submit", event => {
        if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
            event.preventDefault();
            return;
        }
        if (form.hasAttribute("data-loading") && event.submitter) {
            event.submitter.dataset.original = event.submitter.textContent;
            event.submitter.textContent = "Working…";
            event.submitter.disabled = true;
        }
    });
}
window.addEventListener("pageshow", () => {
    for (const button of document.querySelectorAll("button[data-original]")) {
        button.textContent = button.dataset.original;
        button.disabled = false;
        delete button.dataset.original;
    }
});

for (const input of document.querySelectorAll('input[type="file"]')) {
    let previewUrls = [];
    input.addEventListener("change", () => {
        const previews = input.form.querySelector(".previews");
        if (!previews) return;
        previewUrls.forEach(url => URL.revokeObjectURL(url));
        previewUrls = [];
        previews.replaceChildren();
        for (const file of Array.from(input.files).slice(0, 8)) {
            if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) continue;
            const image = document.createElement("img");
            const url = URL.createObjectURL(file);
            previewUrls.push(url);
            image.src = url;
            image.alt = "Preview of " + file.name;
            previews.append(image);
        }
    });
}
if ("IntersectionObserver" in window && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
            if (entry.isIntersecting) {
                entry.target.classList.add("arrive");
                observer.unobserve(entry.target);
            }
        }
    }, {threshold: 0.15});
    document.querySelectorAll(".section .card").forEach(card => observer.observe(card));
}
