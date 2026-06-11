# AceleraX8 - Sistema de Corrida RFID

Sistema para controlar uma corrida com carrinhos identificados por tags RFID R200, interface web em tempo real e comunicacao serial com Arduino/ESP para leitura das tags e acionamento do semaforo.

## Requisitos

- Windows 10 ou superior
- Python 3.10 ou superior
- Navegador web atual
- Arduino IDE, para gravar o firmware da pasta `R200`
- Placa Arduino/ESP conectada via USB
- Leitor RFID R200 ligado na placa
- LEDs do semaforo ligados nos pinos definidos em `R200/R200.ino`

## Dependencias Python

O projeto usa poucas dependencias externas:

- `websockets`: servidor WebSocket usado pela interface web
- `pyserial`: comunicacao serial com Arduino/ESP e leitura do R200
- `pyinstaller`: opcional, somente para gerar o executavel

Instale com:

```powershell
py -m pip install websockets pyserial
```

Para tambem gerar executavel:

```powershell
py -m pip install pyinstaller
```

## Instalacao

1. Instale o Python e marque a opcao para adicionar ao PATH.
2. Abra o PowerShell na pasta do projeto.
3. Instale as dependencias:

```powershell
py -m pip install websockets pyserial
```

4. Abra `R200/R200.ino` na Arduino IDE.
5. Selecione a placa e a porta correta.
6. Grave o firmware na placa.
7. Conecte a placa ao computador via USB.

## Como Executar

Modo recomendado, usando o script:

```powershell
.\iniciar_acelerax8.bat
```

Esse script inicia o servidor Python e abre:

- `index.html`: painel principal da corrida
- `display.html`: tela de exibicao/placar

Modo manual:

```powershell
py Main.py
```

Depois abra os arquivos no navegador:

- `index.html`
- `display.html`

O servidor WebSocket roda em:

```text
ws://localhost:8765
```

## Como Funciona

1. A interface web envia comandos para o servidor Python via WebSocket.
2. O servidor Python detecta a primeira porta serial USB/Arduino disponivel.
3. Ao clicar em **Iniciar**, a interface envia o comando `start`.
4. O backend prepara a corrida e envia pela serial:

```text
iniciar
```

5. O Arduino/ESP recebe o comando, executa o semaforo e depois inicia a leitura RFID.
6. As tags lidas sao enviadas pela serial ao Python.
7. O Python registra voltas, tempos e atualiza a interface em tempo real.

## Pinos do Semaforo

No firmware atual, os LEDs estao configurados assim:

```cpp
#define LED_VERDE 25
#define LED_AMARELO 27
#define LED_VERMELHO 26
```

Altere esses valores em `R200/R200.ino` se a sua ligacao fisica usar outros pinos.

## Tags dos Carrinhos

As tags fixas ficam configuradas em `Main.py`, na lista `CARROS_FIXOS`.

Cada item usa o formato:

```python
(indice, "TAG_RFID")
```

O painel so cria carrinhos para as tags conhecidas nessa lista e que tenham nome preenchido na interface.

## Gerar Executavel

Para gerar o executavel usando o arquivo `server.spec`:

```powershell
py -m PyInstaller server.spec
```

O executavel gerado fica em:

```text
dist/server.exe
```

## Solucao de Problemas

Se aparecer "Nenhuma porta serial detectada":

- confira se a placa esta conectada via USB;
- feche a Arduino IDE ou outro programa que esteja usando a porta;
- clique em **Reconectar Sensor** no painel;
- desconecte e conecte novamente a placa.

Se aparecer erro sobre `pyserial`:

```powershell
py -m pip install pyserial
```

Se aparecer erro sobre `websockets`:

```powershell
py -m pip install websockets
```

Se a porta `8765` estiver em uso:

- feche outra janela antiga do `Main.py`;
- finalize o processo Python antigo;
- execute o sistema novamente.

## Arquivos Principais

- `Main.py`: logica da corrida, leitura serial e comando para o Arduino
- `server.py`: servidor WebSocket e estado compartilhado
- `script.js`: comunicacao da interface com o servidor
- `index.html`: painel principal
- `display.html`: tela de exibicao
- `styles.css`: estilos da interface
- `R200/R200.ino`: firmware do Arduino/ESP
- `iniciar_acelerax8.bat`: inicializador para Windows
