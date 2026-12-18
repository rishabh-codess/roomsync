if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/sw.js").catch(error => {
        console.warn("HOMIE offline notice unavailable", error);
    });
}

const installOption = document.getElementById("install-option");
if (installOption && !matchMedia("(display-mode: standalone)").matches && !navigator.standalone) {
    const installButton = document.getElementById("install-app");
    const guide = document.getElementById("install-guide");
    const appleMobile = /iPhone|iPad|iPod/.test(navigator.userAgent)
        || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    let installPrompt;
    installOption.hidden = !appleMobile;
    window.addEventListener("beforeinstallprompt", event => {
        event.preventDefault();
        installPrompt = event;
        installOption.hidden = false;
    });
    installButton.addEventListener("click", async () => {
        if (!installPrompt) {
            guide.hidden = !guide.hidden;
            return;
        }
        const prompt = installPrompt;
        installPrompt = null;
        installOption.hidden = true;
        await prompt.prompt();
    });
    window.addEventListener("appinstalled", () => {
        installOption.hidden = true;
    });
}
