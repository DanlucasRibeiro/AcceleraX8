const WS_URL = "ws://localhost:8765";
const FIXED_CARS = [
  { id: 0, tag: "0x00471099B0682132FF011271" },
  { id: 1, tag: "0x00471099C0682132FF0111F2" },
  { id: 2, tag: "0x004711526068213E89011474" },
  { id: 3, tag: "0x004711527068213E8A0109D9" },
  { id: 4, tag: "0x004711528068213E8B010AF1" },
  { id: 5, tag: "0x004711595068213EF8011504" },
];

const els = {
  clock: document.querySelector("#clock"),
  subtitle: document.querySelector("#race-subtitle"),
  drivers: document.querySelector("#drivers"),
  wsStatus: document.querySelector("#ws-status"),
  sensorStatus: document.querySelector("#sensor-status"),
  flagStatus: document.querySelector("#flag-status"),
  flagCard: document.querySelector("#flag-card"),
  raceLimit: document.querySelector("#race-limit"),
  raceBestTime: document.querySelector("#race-message"),
  lapsLimit: document.querySelector("#laps-limit"),
  timeLimit: document.querySelector("#time-limit"),
  lastTag: document.querySelector("#last-tag"),
  carList: document.querySelector("#car-list"),
  configBody: document.querySelector("#config-body"),
};

let socket = null;
let reconnectTimer = null;
let carRows = [];

function normalizeTag(value) {
  const clean = String(value || "").trim().toUpperCase();
  if (!clean) return "";
  return clean.startsWith("0X") ? clean : `0X${clean}`;
}

function shortTag(tag) {
  return normalizeTag(tag).replace("0X", "").slice(-6) || "-";
}

function formatTime(seconds) {
  const value = Math.max(0, Number(seconds || 0));
  const minutes = Math.floor(value / 60);
  const secs = Math.floor(value % 60);
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function formatLap(seconds) {
  const value = Number(seconds || 0);
  if (!value) return "--";
  const minutes = Math.floor(value / 60);
  const secs = value - minutes * 60;
  return `${minutes}:${secs.toFixed(3).padStart(6, "0")}`;
}

function send(tipo, payload = {}) {
  if (!socket || socket.readyState !== WebSocket.OPEN) return;
  socket.send(JSON.stringify({ tipo, ...payload }));
}

function createCarRow(car) {
  const row = document.createElement("div");
  row.className = "car-row-edit";
  row.innerHTML = `
    <input class="car-tag" type="text" value="${normalizeTag(car.tag)}" readonly />
    <input class="car-name" type="text" placeholder="Nome do carrinho" value="" />
  `;

  if (els.carList) {
    els.carList.appendChild(row);
    carRows.push(row);
  }
}

function getRacePayload() {
  const corredores = {};
  carRows.forEach((row) => {
    const tag = normalizeTag(row.querySelector(".car-tag").value);
    const name = row.querySelector(".car-name").value.trim();
    if (tag && name) corredores[tag] = name;
  });

  return {
    voltas_limite: Number(els.lapsLimit?.value || 40),
    tempo_limite: Number(els.timeLimit?.value || 10) * 60,
    corredores,
  };
}

function statusLabel(status, safetyCar) {
  if (safetyCar) return "SAFETY";
  const labels = {
    aguardando: "AGUARDANDO",
    preparando: "PREPARANDO",
    correndo: "VERDE",
    finalizada: "FINAL",
  };
  return labels[status] || String(status || "AGUARDANDO").toUpperCase();
}

function updateStatus(corrida) {
  if (els.clock) els.clock.textContent = formatTime(corrida.tempo_restante);
  if (els.subtitle) els.subtitle.textContent = `R200 RFID | ${corrida.porta_serial || "sem porta"}`;
  if (els.sensorStatus)
    els.sensorStatus.textContent = corrida.sensor_conectado
      ? `ONLINE ${corrida.porta_serial || ""}`.trim()
      : "OFFLINE";
  if (els.flagStatus)
    els.flagStatus.textContent = statusLabel(corrida.status, corrida.safety_car);
  if (els.raceLimit)
    els.raceLimit.textContent = `${corrida.voltas_limite || 40} VOLTAS`;
  if (els.raceBestTime)
    els.raceBestTime.textContent = corrida.melhor_tempo ? formatLap(corrida.melhor_tempo) : "Aguardando";
  if (els.lastTag) els.lastTag.value = corrida.ultima_tag || "";

  if (els.flagCard) {
    els.flagCard.classList.toggle("status-warning", Boolean(corrida.safety_car));
    els.flagCard.classList.toggle("status-success", !corrida.safety_car);
  }
}

function renderCars(carros) {
  if (!carros.length) {
    els.drivers.innerHTML = `
      <li class="empty-row">Digite o nome dos carrinhos que vao correr e inicie a corrida.</li>
    `;
    return;
  }

  els.drivers.innerHTML = carros
    .map((carro, index) => {
      const status = carro.finalizado ? "FINAL" : carro.largou ? "PISTA" : "BOX";
      return `
        <li class="driver-row">
          <span class="position pos-${index + 1}">${index + 1}</span>
          <span class="number">#${shortTag(carro.tag)}</span>
          <div class="driver">
            <span class="team-color car-${index % 8}"></span>
            <div class="driver-info">
              <div class="driver-line">
                <span class="code">${carro.nome}</span>
              </div>
              <div class="team">${normalizeTag(carro.tag)}</div>
            </div>
          </div>
          <span class="laps">${carro.voltas}</span>
          <span class="best">${formatLap(carro.melhor)}</span>
          <span class="last">${formatLap(carro.ultima)}</span>
          <span class="interval ${status.toLowerCase()}">${status}</span>
        </li>
      `;
    })
    .join("");
}

function connect() {
  socket = new WebSocket(WS_URL);

  socket.addEventListener("open", () => {
    els.wsStatus.textContent = "WebSocket conectado";
  });

  socket.addEventListener("message", (event) => {
    const data = JSON.parse(event.data);
    if (data.tipo !== "estado") return;
    updateStatus(data.corrida || {});
    renderCars(data.carros || []);
  });

  socket.addEventListener("close", () => {
    els.wsStatus.textContent = "WebSocket desconectado";
    clearTimeout(reconnectTimer);
    reconnectTimer = setTimeout(connect, 1000);
  });

  socket.addEventListener("error", () => {
    els.wsStatus.textContent = "Erro no WebSocket";
    socket.close();
  });
}

document.querySelector("#toggle-config")?.addEventListener("click", () => {
  els.configBody?.classList.toggle("is-collapsed");
});

document.querySelector("#start-race")?.addEventListener("click", () => send("start", getRacePayload()));
document.querySelector("#restart-race")?.addEventListener("click", () => send("restart", getRacePayload()));
document.querySelector("#safety-car")?.addEventListener("click", () => send("safety_toggle"));
document.querySelector("#finish-race")?.addEventListener("click", () => send("finish"));
document.querySelector("#reset-race")?.addEventListener("click", () => send("reset"));
document.querySelector("#sensor-reconnect")?.addEventListener("click", () => send("sensor_reconnect"));

if (els.carList) {
  FIXED_CARS.forEach(createCarRow);
}
connect();
renderCars([]);
