document.documentElement.classList.add("js");
// A missing private object must not obscure the remaining room photos.
for (const image of document.querySelectorAll(".gallery img")) {
    const unavailable = () => {
        const message = document.createElement("p");
        message.textContent = "Photo unavailable";
        image.replaceWith(message);
    };
    image.addEventListener("error", unavailable, {once: true});
    if (image.complete && !image.naturalWidth) unavailable();
}
const help = document.querySelector("#homie-help");
const launchHelp = document.querySelector(".help-launch");
if (help && launchHelp && typeof help.showModal === "function") {
    launchHelp.hidden = false;
    launchHelp.addEventListener("click", () => help.showModal());
    const log = help.querySelector(".help-log");
    const input = help.querySelector("#help-input");
    const answers = Array.from(help.querySelector("template").content.querySelectorAll("a"));
    function reply(question) {
        const words = question.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
        if (!words) return;
        const ranked = answers.map(answer => ({
            answer,
            score: Math.max(0, ...answer.dataset.terms.split("|").map(term =>
                (" " + words + " ").includes(" " + term + " ") ? term.length : 0))
        })).sort((a, b) => b.score - a.score);
        const prompt = document.createElement("p");
        prompt.className = "help-prompt";
        prompt.textContent = question;
        const response = document.createElement("p");
        if (ranked[0].score) {
            const answer = ranked[0].answer;
            const link = document.createElement("a");
            link.href = answer.href;
            link.textContent = "Open page";
            response.append(answer.textContent + " ", link);
        } else {
            response.textContent = "I can help with room listings, roommate profiles, verification, passwords and safety. Which topic do you need?";
        }
        log.append(prompt, response);
        log.scrollTop = log.scrollHeight;
        input.value = "";
    }
    help.querySelector(".help-question").addEventListener("submit", event => {
        event.preventDefault();
        reply(input.value.trim());
    });
    help.querySelectorAll(".help-topics button").forEach(button =>
        button.addEventListener("click", () => reply(button.textContent)));
}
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
