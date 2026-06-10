import asyncio
import json
import sys
import threading
from copy import deepcopy
from pathlib import Path

import websockets

HOST = "0.0.0.0"
PORT = 8765


def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BEST_TIME_PATH = app_dir() / "best_time.txt"


def load_best_time():
    if not BEST_TIME_PATH.exists():
        return 0.0

    try:
        return max(0.0, float(BEST_TIME_PATH.read_text().strip() or 0.0))
    except (ValueError, OSError):
        return 0.0


def save_best_time(value):
    try:
        BEST_TIME_PATH.write_text(f"{value:.3f}")
    except OSError:
        pass


def set_best_time(value):
    if not value:
        return

    with state_lock:
        atual = config_corrida.get("melhor_tempo") or 0.0
        if atual and value >= atual:
            return

        melhor = round(value, 3)
        config_corrida["melhor_tempo"] = melhor
        save_best_time(melhor)


clients = set()
estado_corrida = {}
comandos = []
state_lock = threading.Lock()

config_corrida = {
    "status": "aguardando",
    "voltas_limite": 40,
    "tempo_limite": 600,
    "tempo_restante": 600,
    "safety_car": False,
    "sensor_conectado": False,
    "porta_serial": "",
    "ultima_tag": "",
    "mensagem": "Aguardando configuracao",
    "melhor_tempo": load_best_time(),
}


def _inteiro_positivo(valor, padrao):
    try:
        return max(1, int(valor))
    except (TypeError, ValueError):
        return padrao


async def processar_mensagem(message):
    try:
        dados = json.loads(message)
    except json.JSONDecodeError:
        return

    tipo = dados.get("tipo")

    if tipo in ("start", "restart"):
        voltas = _inteiro_positivo(dados.get("voltas_limite"), 40)
        tempo = _inteiro_positivo(dados.get("tempo_limite"), 600)
        corredores = {
            str(tag).strip(): str(nome).strip()
            for tag, nome in dados.get("corredores", {}).items()
            if str(tag).strip() and str(nome).strip()
        }

        with state_lock:
            if not corredores:
                config_corrida.update(
                    {
                        "status": "aguardando",
                        "tempo_restante": config_corrida.get("tempo_limite", 600),
                        "safety_car": False,
                        "mensagem": "Informe ao menos um carrinho",
                    }
                )
                return

            config_corrida.update(
                {
                    "status": "preparando",
                    "voltas_limite": voltas,
                    "tempo_limite": tempo,
                    "tempo_restante": tempo,
                    "safety_car": False,
                    "mensagem": "Corrida preparada",
                }
            )
            comandos.append(
                {
                    "tipo": tipo,
                    "voltas_limite": voltas,
                    "tempo_limite": tempo,
                    "corredores": corredores,
                }
            )
        return

    if tipo in ("safety_toggle", "finish", "sensor_reconnect"):
        with state_lock:
            comandos.append({"tipo": tipo})
        return

    if tipo == "reset":
        with state_lock:
            config_corrida.update(
                {
                    "status": "aguardando",
                    "tempo_restante": config_corrida.get("tempo_limite", 600),
                    "safety_car": False,
                    "mensagem": "Corrida reiniciada",
                }
            )
            comandos.append({"tipo": "reset"})


def consumir_comandos():
    with state_lock:
        pendentes = list(comandos)
        comandos.clear()
    return pendentes


def atualizar_config(**kwargs):
    with state_lock:
        config_corrida.update(kwargs)


def substituir_estado(novo_estado):
    with state_lock:
        estado_corrida.clear()
        estado_corrida.update(novo_estado)


def atualizar_carro(chave, dados):
    with state_lock:
        estado_corrida[chave] = dados


def snapshot_estado():
    with state_lock:
        return deepcopy(config_corrida), deepcopy(estado_corrida)


async def handler(websocket):
    clients.add(websocket)
    try:
        async for message in websocket:
            await processar_mensagem(message)
    finally:
        clients.discard(websocket)


async def broadcast():
    while True:
        if clients:
            corrida, estado = snapshot_estado()
            carros = []

            for chave, d in list(estado.items()):
                if not d.get("ativo"):
                    continue

                carros.append(
                    {
                        "tag": chave,
                        "cor": d.get("cor", chave),
                        "nome": d.get("nome") or chave,
                        "voltas": d.get("voltas", 0),
                        "ultima": d.get("ultima_volta") or 0,
                        "melhor": d.get("melhor_volta") or 0,
                        "largou": d.get("largou", False),
                        "finalizado": d.get("finalizado", False),
                    }
                )

            carros.sort(key=lambda x: (-x["voltas"], x["melhor"] or 999999, x["nome"]))

            msg = json.dumps(
                {
                    "tipo": "estado",
                    "corrida": corrida,
                    "carros": carros,
                }
            )
            await asyncio.gather(*[c.send(msg) for c in clients], return_exceptions=True)

        await asyncio.sleep(0.1)


async def main():
    try:
        await websockets.serve(handler, HOST, PORT)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 10048 or getattr(exc, "errno", None) == 10048:
            print(
                f"Erro: a porta {PORT} ja esta em uso. "
                "Feche a outra janela do AceleraX8/Main.py ou finalize o processo antigo."
            )
            return
        raise

    print(f"Servidor WebSocket rodando em ws://localhost:{PORT}")
    asyncio.create_task(broadcast())
    await asyncio.Future()


def start_server_background():
    thread = threading.Thread(target=lambda: asyncio.run(main()), daemon=True)
    thread.start()
    return thread


if __name__ == "__main__":
    asyncio.run(main())
