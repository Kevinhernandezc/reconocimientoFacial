const logoutButton = document.querySelector("#logoutButton");
const tabButtons = document.querySelectorAll(".tab-button");
const tabPanels = document.querySelectorAll(".tab-panel");
const imageForm = document.querySelector("#imageForm");
const imageInput = document.querySelector("#imageInput");
const imageFileName = document.querySelector("#imageFileName");
const imageStatus = document.querySelector("#imageStatus");
const saveImagesButton = document.querySelector("#saveImagesButton");
const videoForm = document.querySelector("#videoForm");
const videoInput = document.querySelector("#videoInput");
const fileName = document.querySelector("#fileName");
const frameInterval = document.querySelector("#frameInterval");
const threshold = document.querySelector("#threshold");
const analyzeButton = document.querySelector("#analyzeButton");
const progress = document.querySelector("#progress");
const statusText = document.querySelector("#statusText");
const summaryText = document.querySelector("#summaryText");
const emptyState = document.querySelector("#emptyState");
const emptyStateText = document.querySelector("#emptyStateText");
const topPercent = document.querySelector("#topPercent");
const resultsTableWrap = document.querySelector("#resultsTableWrap");
const resultsBody = document.querySelector("#resultsBody");

if (localStorage.getItem("faceVideoLoggedIn") !== "true") {
  window.location.replace("/login");
}

logoutButton.addEventListener("click", () => {
  localStorage.removeItem("faceVideoLoggedIn");
  window.location.href = "/login";
});

tabButtons.forEach((button) => {
  button.addEventListener("click", () => {
    tabButtons.forEach((item) => item.classList.remove("active"));
    tabPanels.forEach((panel) => panel.classList.remove("active"));
    button.classList.add("active");
    document.querySelector(`#${button.dataset.tab}`).classList.add("active");
  });
});

imageInput.addEventListener("change", () => {
  const count = imageInput.files.length;
  imageFileName.textContent = count ? `${count} imagen(es) seleccionada(s)` : "Seleccionar imagenes";
});

imageForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const files = Array.from(imageInput.files);
  if (files.length === 0) {
    imageStatus.textContent = "Selecciona al menos una imagen.";
    return;
  }

  const formData = new FormData();
  formData.append("label", document.querySelector("#personName").value);
  formData.append("person_identifier", document.querySelector("#personIdentifier").value);
  files.forEach((file) => formData.append("files", file));

  saveImagesButton.disabled = true;
  imageStatus.textContent = "Guardando persona y procesando embeddings...";

  try {
    const response = await fetch("/reference-images", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "No se pudieron guardar las imagenes.");
    }
    imageStatus.textContent = `Persona guardada. ID interno ${data.person_id}, imagenes: ${data.count}.`;
    imageForm.reset();
    imageFileName.textContent = "Seleccionar imagenes";
  } catch (error) {
    imageStatus.textContent = error.message;
  } finally {
    saveImagesButton.disabled = false;
  }
});

videoInput.addEventListener("change", () => {
  const file = videoInput.files[0];
  fileName.textContent = file ? file.name : "Seleccionar video";
});

videoForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const file = videoInput.files[0];
  if (!file) {
    statusText.textContent = "Selecciona un video antes de analizar.";
    return;
  }

  const formData = new FormData();
  formData.append("video", file);
  formData.append("frame_interval", frameInterval.value || "15");
  formData.append("threshold", threshold.value || "0.35");

  analyzeButton.disabled = true;
  progress.hidden = false;
  statusText.textContent = "Analizando video. Puede tardar segun el tamano del archivo...";

  try {
    const response = await fetch("/compare-video", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "No se pudo analizar el video.");
    }

    renderResults(data);
    statusText.textContent = "Analisis completado.";
  } catch (error) {
    statusText.textContent = error.message;
  } finally {
    analyzeButton.disabled = false;
    progress.hidden = true;
  }
});

function renderResults(data) {
  const matches = data.matches || [];
  const best = data.best_candidate
    ? ` Mejor candidato: ${data.best_candidate.person_name} (${Number(data.best_candidate.distance).toFixed(4)}).`
    : "";
  const minConfidence = data.min_confidence_percent || 20;
  summaryText.textContent = `${data.frames_checked} frames revisados, ${data.faces_detected || 0} rostros detectados, ${data.matches_found} coincidencias encontradas con minimo ${minConfidence}%.${best}`;
  resultsBody.innerHTML = "";

  if (matches.length === 0) {
    emptyState.hidden = false;
    resultsTableWrap.hidden = true;
    topPercent.textContent = "0%";
    emptyStateText.textContent = bestCandidateText(data);
    return;
  }

  const bestPercent = Math.max(...matches.map((match) => Number(match.confidence_percent) || 0));
  topPercent.textContent = `${bestPercent.toFixed(2)}%`;
  emptyStateText.textContent = `${matches.length} coincidencia(s) encontradas.`;
  emptyState.hidden = false;
  resultsTableWrap.hidden = false;

  matches
    .sort((left, right) => right.confidence_percent - left.confidence_percent)
    .forEach((match) => {
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>${escapeHtml(match.person_name)}</td>
        <td>${escapeHtml(match.person_identifier || "N/D")}</td>
        <td>${match.frame_index}</td>
        <td class="percent">${Number(match.confidence_percent).toFixed(2)}%</td>
        <td>${Number(match.distance).toFixed(4)}</td>
      `;
      resultsBody.appendChild(row);
    });
}

function bestCandidateText(data) {
  if (!data.best_candidate) {
    return "No se detectaron rostros comparables en los frames revisados.";
  }

  const suggestedThreshold = Math.min(1, Number(data.best_candidate.distance) + 0.05).toFixed(2);
  return `Sin coincidencias validas. Mejor candidato: ${data.best_candidate.person_name}, distancia ${Number(data.best_candidate.distance).toFixed(4)}, confianza ${Number(data.best_candidate.confidence_percent).toFixed(2)}%. Se requiere minimo 20%.`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
