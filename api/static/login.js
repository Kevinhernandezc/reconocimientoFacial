const loginForm = document.querySelector("#loginForm");
const loginError = document.querySelector("#loginError");

if (localStorage.getItem("faceVideoLoggedIn") === "true") {
  window.location.replace("/main");
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.hidden = true;

  const formData = new FormData(loginForm);
  const response = await fetch("/login", {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    loginError.textContent = data.detail || "No se pudo iniciar sesion.";
    loginError.hidden = false;
    return;
  }

  localStorage.setItem("faceVideoLoggedIn", "true");
  window.location.href = "/main";
});
