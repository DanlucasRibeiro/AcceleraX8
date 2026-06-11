import re
import time
from dataclasses import dataclass, field
from threading import Event, Lock, Thread

import server

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

SERIAL_EXCEPTIONS = (OSError,) if serial is None else (OSError, serial.SerialException)

TAG_RE = re.compile(r"(0x[0-9a-fA-F]{8,}|[0-9a-fA-F]{12,})")
ANTI_RELEITURA_SEG = 3.0
CARROS_FIXOS = [
    (0, "0x00471099B0682132FF011271"),
    (1, "0x00471099C0682132FF0111F2"),
    (2, "0x004711526068213E89011474"),
    (3, "0x004711527068213E8A0109D9"),
    (4, "0x004711528068213E8B010AF1"),
    (5, "0x004711595068213EF8011504"),
]


@dataclass
class EstadoLocal:
    corredores: dict = field(default_factory=dict)
    carros: dict = field(default_factory=dict)
    status: str = "aguardando"
    voltas_limite: int = 40
    tempo_limite: int = 600
    inicio_monotonic: float | None = None
    leituras_recentes: dict = field(default_factory=dict)
    parar_sensor: Event = field(default_factory=Event)
    porta_serial: str = ""
    conexao_serial: object | None = None
    serial_lock: Lock = field(default_factory=Lock)


estado = EstadoLocal()


def enviar_comando_arduino(comando):
    with estado.serial_lock:
        conexao = estado.conexao_serial
        if conexao is None or not getattr(conexao, "is_open", False):
            server.atualizar_config(mensagem="Serial nao conectada para enviar comando ao Arduino")
            return False

        try:
            conexao.write(f"{comando}\n".encode("utf-8"))
            conexao.flush()
        except SERIAL_EXCEPTIONS as exc:
            server.atualizar_config(mensagem=f"Falha ao enviar comando ao Arduino: {exc}")
            return False

    return True


def normalizar_tag(valor):
    tag = str(valor).strip().upper()
    if not tag:
        return ""
    if not tag.startswith("0X"):
        tag = f"0X{tag}"
    return tag


def formatar_tag_curta(tag):
    tag = normalizar_tag(tag).replace("0X", "")
    return tag[-6:] if tag else ""


def detectar_primeira_porta():
    if list_ports is None:
        return ""

    portas = list(list_ports.comports())
    if not portas:
        return ""

    preferidas = [
        porta
        for porta in portas
        if any(
            termo in f"{porta.description} {porta.manufacturer}".lower()
            for termo in ("usb", "uart", "serial", "ch340", "cp210", "esp32", "arduino")
        )
    ]
    escolhida = (preferidas or portas)[0]
    return escolhida.device


def abrir_serial():
    if serial is None:
        server.atualizar_config(
            sensor_conectado=False,
            porta_serial="",
            mensagem="Instale pyserial para ler o R200: py -m pip install pyserial",
        )
        return None

    porta = detectar_primeira_porta()
    if not porta:
        server.atualizar_config(
            sensor_conectado=False,
            porta_serial="",
            mensagem="Nenhuma porta serial detectada",
        )
        return None

    try:
        conexao = serial.Serial(porta, 115200, timeout=1)
    except serial.SerialException as exc:
        server.atualizar_config(
            sensor_conectado=False,
            porta_serial=porta,
            mensagem=f"Falha ao abrir {porta}: {exc}",
        )
        return None

    estado.porta_serial = porta
    server.atualizar_config(
        sensor_conectado=True,
        porta_serial=porta,
        mensagem=f"Sensor conectado em {porta}",
    )
    return conexao


def extrair_tag(linha):
    match = TAG_RE.search(linha)
    if not match:
        return ""
    return normalizar_tag(match.group(1))


def criar_carros(corredores):
    carros = {}
    cores = ["vermelho", "azul", "verde", "amarelo", "branco", "preto", "laranja", "roxo"]

    for indice, tag_fixa in CARROS_FIXOS:
        tag = normalizar_tag(tag_fixa)
        nome = str(corredores.get(tag, "")).strip()
        if not nome:
            continue

        carros[tag] = {
            "ativo": True,
            "tag": tag,
            "cor": cores[indice % len(cores)],
            "nome": nome,
            "voltas": 0,
            "ultima_volta": 0,
            "melhor_volta": 0,
            "largou": False,
            "finalizado": False,
            "ultimo_cruzamento": None,
        }

    return carros


def preparar_corrida(comando):
    nomes_recebidos = {
        normalizar_tag(tag): str(nome).strip()
        for tag, nome in comando.get("corredores", {}).items()
        if normalizar_tag(tag) and str(nome).strip()
    }
    tags_fixas = {normalizar_tag(tag) for _, tag in CARROS_FIXOS}
    estado.corredores = {
        tag: nome
        for tag, nome in nomes_recebidos.items()
        if tag in tags_fixas
    }
    estado.carros = criar_carros(estado.corredores)
    if not estado.carros:
        estado.status = "aguardando"
        estado.inicio_monotonic = None
        estado.leituras_recentes.clear()
        server.substituir_estado({})
        server.atualizar_config(
            status="aguardando",
            tempo_restante=estado.tempo_limite,
            safety_car=False,
            mensagem="Informe ao menos um carrinho",
        )
        return

    estado.status = "correndo"
    estado.voltas_limite = int(comando.get("voltas_limite", 40))
    estado.tempo_limite = int(comando.get("tempo_limite", 600))
    estado.inicio_monotonic = time.monotonic()
    estado.leituras_recentes.clear()

    comando_enviado = enviar_comando_arduino("iniciar")

    server.substituir_estado(estado.carros)
    server.atualizar_config(
        status="correndo",
        voltas_limite=estado.voltas_limite,
        tempo_limite=estado.tempo_limite,
        tempo_restante=estado.tempo_limite,
        safety_car=False,
        mensagem=(
            "Corrida em andamento - semaforo iniciado"
            if comando_enviado
            else "Corrida em andamento - falha ao iniciar semaforo"
        ),
    )


def resetar_corrida():
    estado.corredores = {}
    estado.carros = {}
    estado.status = "aguardando"
    estado.inicio_monotonic = None
    estado.leituras_recentes.clear()
    server.substituir_estado({})
    server.atualizar_config(
        status="aguardando",
        tempo_restante=estado.tempo_limite,
        safety_car=False,
        ultima_tag="",
        mensagem="Aguardando configuracao",
    )


def finalizar_corrida(mensagem="Corrida finalizada"):
    estado.status = "finalizada"
    for carro in estado.carros.values():
        carro["finalizado"] = True
    server.substituir_estado(estado.carros)
    server.atualizar_config(status="finalizada", tempo_restante=0, mensagem=mensagem)


def registrar_passagem(tag):
    tag = normalizar_tag(tag)
    agora = time.monotonic()
    server.atualizar_config(ultima_tag=tag, mensagem=f"Tag lida: {formatar_tag_curta(tag)}")

    if estado.status != "correndo":
        return

    if tag not in estado.carros:
        server.atualizar_config(mensagem=f"Tag nao cadastrada: {formatar_tag_curta(tag)}")
        return

    ultima_leitura = estado.leituras_recentes.get(tag, 0)
    if agora - ultima_leitura < ANTI_RELEITURA_SEG:
        return
    estado.leituras_recentes[tag] = agora

    carro = estado.carros[tag]
    if carro["finalizado"]:
        return

    if not carro["largou"]:
        carro["largou"] = True
        carro["ultimo_cruzamento"] = agora
        server.atualizar_carro(tag, carro)
        return

    tempo_volta = agora - (carro["ultimo_cruzamento"] or agora)
    carro["ultimo_cruzamento"] = agora
    carro["voltas"] += 1
    carro["ultima_volta"] = round(tempo_volta, 3)
    if not carro["melhor_volta"] or tempo_volta < carro["melhor_volta"]:
        carro["melhor_volta"] = round(tempo_volta, 3)
        server.set_best_time(carro["melhor_volta"])

    if carro["voltas"] >= estado.voltas_limite:
        carro["finalizado"] = True

    server.atualizar_carro(tag, carro)

    if any(c["finalizado"] for c in estado.carros.values()):
        finalizar_corrida("Limite de voltas atingido")


def atualizar_cronometro():
    if estado.status != "correndo" or estado.inicio_monotonic is None:
        return

    decorrido = time.monotonic() - estado.inicio_monotonic
    restante = max(0, int(estado.tempo_limite - decorrido))
    server.atualizar_config(tempo_restante=restante)

    if restante <= 0:
        finalizar_corrida("Tempo limite atingido")


def processar_comandos():
    for comando in server.consumir_comandos():
        tipo = comando.get("tipo")

        if tipo in ("start", "restart"):
            preparar_corrida(comando)
        elif tipo == "reset":
            resetar_corrida()
        elif tipo == "finish":
            finalizar_corrida()
        elif tipo == "safety_toggle":
            corrida, _ = server.snapshot_estado()
            server.atualizar_config(safety_car=not corrida.get("safety_car", False))
        elif tipo == "sensor_reconnect":
            estado.parar_sensor.set()


def loop_sensor():
    while True:
        estado.parar_sensor.clear()
        conexao = abrir_serial()

        if conexao is None:
            time.sleep(3)
            continue

        with estado.serial_lock:
            estado.conexao_serial = conexao

        try:
            while not estado.parar_sensor.is_set():
                linha = conexao.readline().decode("utf-8", errors="ignore").strip()
                if not linha:
                    continue

                tag = extrair_tag(linha)
                if tag:
                    registrar_passagem(tag)
        except serial.SerialException as exc:
            server.atualizar_config(
                sensor_conectado=False,
                mensagem=f"Sensor desconectado: {exc}",
            )
        finally:
            with estado.serial_lock:
                if estado.conexao_serial is conexao:
                    estado.conexao_serial = None
                try:
                    conexao.close()
                except Exception:
                    pass
            server.atualizar_config(sensor_conectado=False)
            time.sleep(1)


def main():
    server.start_server_background()
    Thread(target=loop_sensor, daemon=True).start()
    print("Sistema de corrida iniciado. Abra index.html no navegador.")

    while True:
        processar_comandos()
        atualizar_cronometro()
        time.sleep(0.1)


if __name__ == "__main__":
    main()
