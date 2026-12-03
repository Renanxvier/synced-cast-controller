# SyncedCast Controller

Painel web para controlar, em tempo real, cenas e áudio do OBS Studio pelo navegador ou celular conectado à mesma rede local. O projeto também oferece um roteiro (rundown) compartilhado para organizar os blocos de uma transmissão.

## Recursos

- Alternância de cenas e controle de mute das entradas de áudio do OBS.
- Atualizações em tempo real entre clientes por WebSockets.
- Roteiro de transmissão com tópicos, duração e temporizador de bloco.
- Modo de simulação para testar o painel sem uma instância do OBS Studio.

## Stack

- **Backend:** Python, FastAPI, WebSockets nativos e `obsws-python`.
- **Frontend:** HTML5, CSS3 e JavaScript Vanilla.
- **Testes:** Pytest e HTTPX.

## Requisitos

- Python 3.10 ou superior.
- Windows para usar o atalho `iniciar-live.bat` (o servidor também pode ser iniciado manualmente).
- OBS Studio com o servidor WebSocket habilitado para controlar uma transmissão real.

## Instalação e execução

Abra o PowerShell na raiz do repositório e crie um ambiente virtual:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

Crie o arquivo local de configuração a partir do exemplo, se ainda não existir. O `.env` não é versionado; preserve o arquivo se já tiver uma configuração local:

```powershell
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
```

Por padrão, o exemplo habilita o modo de simulação. Inicie o servidor de uma das seguintes formas:

```powershell
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

Ou, no Windows, execute `iniciar-live.bat` a partir da raiz do projeto. O atalho usa o ambiente virtual `venv` criado acima.

Abra [http://localhost:8000](http://localhost:8000) no computador que está executando o servidor. Para acessar pelo celular, conecte-o à mesma rede local e abra `http://<IP-DO-COMPUTADOR>:8000`. O acesso pela rede pode exigir a liberação da porta 8000 no firewall.

## Modo de simulação

Com `MOCK_OBS=true` em `backend/.env`, o painel usa cenas e entradas de áudio de demonstração e mantém as alterações em memória. Assim, é possível experimentar o fluxo do painel sem abrir o OBS Studio ou configurar uma conexão WebSocket.

## Conectar ao OBS Studio

1. No OBS Studio, habilite o servidor WebSocket nas configurações de ferramentas e defina uma senha.
2. Edite `backend/.env` com o endereço e a porta do servidor WebSocket do OBS, a senha configurada e `MOCK_OBS=false`. Exemplo:

   ```dotenv
   OBS_HOST=localhost
   OBS_PORT=4455
   OBS_PASSWORD=sua_senha_do_obs
   MOCK_OBS=false
   ```

3. Reinicie o servidor SyncedCast Controller. Se o OBS estiver em outro computador, use o endereço IP dele em `OBS_HOST` e permita a conexão na rede/firewall.

Mantenha a senha somente em `backend/.env`; nunca a publique no repositório.

## Testes automatizados

Na raiz do projeto, com o ambiente virtual ativado e as dependências instaladas, execute:

```powershell
pytest -v
```

Os testes ativam o modo simulado para não depender de uma instância real do OBS.

---

Desenvolvido por **SyncedCorp**.
