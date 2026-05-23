const registerForm = document.querySelector("#registerForm");
const registerError = document.querySelector("#registerError");

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  registerError.hidden = true;

  const response = await fetch("/register", {
    method: "POST",
    body: new FormData(registerForm),
  });

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    registerError.textContent = data.detail || "No se pudo registrar el usuario.";
    registerError.hidden = false;
    return;
  }

  window.location.href = "/login";
});
