# -*- coding: utf-8 -*-
"""
Nova Switch Local 1.5
Controla interruptores Wi-Fi Novadigital (plataforma Tuya) direto pela rede local.
A internet so e usada em "Obter chaves": voce autoriza pelo app Tuya Smart ou
Smart Life, lendo um QR Code, e o programa baixa a chave local de cada aparelho.
"""
import json
import os
import queue
import socket
import sys
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkinter import filedialog, messagebox, ttk

# com pythonw nao existe console: evita erro em qualquer print das bibliotecas
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

try:
    import qrcode
    import tinytuya
    from tuya_sharing import CustomerApi, LoginControl
    from tuya_sharing.customerapi import CustomerTokenInfo
except ImportError as _e:
    _r = tk.Tk()
    _r.withdraw()
    messagebox.showerror("Nova Switch Local",
                         f"Falta ou falhou uma biblioteca: {_e}.\n\nFeche e abra pelo arquivo "
                         "Nova_Switch.bat, que instala sozinho.")
    sys.exit(1)

PASTA = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(PASTA, "interruptores.json")     # local padrao dos dados
CONFIG = os.path.join(PASTA, "nova_switch.cfg")         # guarda so o local escolhido
INTERVALO_MS = 5000          # atualizacao do estado
TEMPO_BUSCA = 6              # segundos ouvindo a rede
PORTA = 6668                 # porta local dos aparelhos Tuya
VERSOES = ("3.3", "3.4", "3.5", "3.1")
CATEGORIAS = ("kg", "tdq")   # kg = interruptor, tdq = modulo rele/disjuntor
# Login por QR Code do SDK oficial da Tuya (tuya-device-sharing-sdk). Este ID e
# publico: e o que a Tuya criou para a integracao do Home Assistant.
CLIENTE = "HA_3y9q4ak7g4ephrvke"
ESQUEMA = "haauthorize"
VALIDADE_QR = 170            # segundos
COR = dict(fundo="#1b1f27", card="#262c37", texto="#eef1f6", fraco="#9aa5b5",
           on="#2fa866", off="#465063", erro="#e08a5b", botao="#343c4a")
FONTE = "Segoe UI"


# ------------------------------------------------------------ nucleo (sem tela)
def ler_local():
    """Caminho do JSON escolhido em Configuracoes, ou o padrao."""
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return f.read().strip() or ARQUIVO
    except FileNotFoundError:
        return ARQUIVO


def gravar_local(caminho):
    with open(CONFIG, "w", encoding="utf-8") as f:
        f.write(caminho)


def carregar(caminho):
    """Le o JSON: {"codigo_usuario": "...", "interruptores": [...]}.

    Aceita tambem o formato antigo, que era so a lista de interruptores.
    """
    with open(caminho, encoding="utf-8-sig") as f:
        dados = json.load(f)
    if isinstance(dados, list):
        dados = {"interruptores": dados}
    lista = dados.get("interruptores") if isinstance(dados, dict) else None
    if not isinstance(lista, list) or not all(isinstance(d, dict) and d.get("id") for d in lista):
        raise ValueError("este arquivo não é do Nova Switch.")
    dados["codigo_usuario"] = str(dados.get("codigo_usuario") or "")
    return dados


def salvar(caminho, dados):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def ouvir_rede():
    """Ouve os anuncios dos aparelhos. Devolve {id: {"ip":..., "versao":...}}."""
    achados = tinytuya.deviceScan(verbose=False, maxretry=TEMPO_BUSCA, color=False, poll=False)
    return {d["gwId"]: {"ip": ip, "versao": str(d.get("version") or "3.3")}
            for ip, d in achados.items() if d.get("gwId")}


def redes_locais():
    """Prefixos /24 das placas de rede deste PC, ex.: ["192.168.0"]."""
    ips = []
    try:                        # placa que sai para a internet vem primeiro
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.connect(("8.8.8.8", 53))      # UDP: nao envia nada
            ips.append(u.getsockname()[0])
    except OSError:
        pass
    try:
        ips += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    redes = []
    for ip in ips:
        a, b = (int(x) for x in ip.split(".")[:2])
        privado = a == 10 or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)
        rede = ip.rsplit(".", 1)[0]
        if privado and rede not in redes:
            redes.append(rede)
    return redes


def porta_aberta(ip):
    try:
        with socket.create_connection((ip, PORTA), timeout=1.5):
            return True
    except OSError:
        return False


def identificar(ip, candidatos, achados):
    """Descobre de quem e o IP: so o dono da chave certa responde com o estado."""
    for d in candidatos:
        ultima = d.get("versao")
        for versao in sorted(VERSOES, key=lambda v: v != ultima):
            if d["id"] in achados:
                break           # ja apareceu em outro IP
            try:
                r = tinytuya.OutletDevice(
                    d["id"], ip, d["chave"], version=float(versao), connection_timeout=3,
                    connection_retry_limit=1, connection_retry_delay=0).status()
            except Exception:
                continue
            if isinstance(r, dict) and isinstance(r.get("dps"), dict) and r["dps"]:
                return d["id"], {"ip": ip, "versao": versao}
    return None


def procurar_na_rede(dados, avisar):
    """Testa a porta dos aparelhos IP por IP, uma rede de cada vez, e para assim
    que todos os que tem chave aparecem. avisar(id, dados) e chamado a cada achado.

    Devolve (achados, redes varridas, IPs com aparelho nao reconhecido).
    """
    achados, redes, outros = {}, [], []
    faltam = [d for d in dados if d.get("chave")]

    def anotar(dev_id, d):
        if dev_id not in achados:
            achados[dev_id] = d
            avisar(dev_id, d)

    def completo():
        return faltam and all(d["id"] in achados for d in faltam)

    for rede in redes_locais():
        redes.append(rede)
        alvos = [f"{rede}.{n}" for n in range(1, 255)]
        if len(redes) == 1:     # IPs salvos entram ja na primeira rodada
            alvos += [d["ip"] for d in faltam if d.get("ip") and d["ip"] not in alvos]
        with ThreadPoolExecutor(max_workers=256) as ex:
            abertos = [ip for ip, ok in zip(alvos, ex.map(porta_aberta, alvos)) if ok]
        outros += abertos
        if abertos and faltam:
            time.sleep(0.5)     # o aparelho precisa liberar a conexao do teste
            ex = ThreadPoolExecutor(max_workers=16)
            for f in as_completed([ex.submit(identificar, ip, faltam, achados) for ip in abertos]):
                if f.result():
                    anotar(*f.result())
                if completo():
                    break       # nao espera os aparelhos sem chave
            ex.shutdown(wait=False, cancel_futures=True)
        if completo():
            break
    if faltam and not completo():
        try:                    # ultimo recurso: ouvir os anuncios
            for dev_id, d in ouvir_rede().items():
                anotar(dev_id, d)
        except Exception:
            pass
    meus = {a["ip"] for a in achados.values()}
    return achados, redes, [ip for ip in outros if ip not in meus]


def pedir_qr(codigo):
    """Pede a Tuya um login por QR Code. Devolve (controle, token)."""
    controle = LoginControl()
    r = controle.qr_code(CLIENTE, ESQUEMA, codigo)
    if not r.get("success"):
        raise RuntimeError(f"A Tuya recusou o código de usuário: {motivo_tuya(r)}")
    return controle, r["result"]["qrcode"]


def esperar_leitura(controle, token, codigo, cancelado):
    """Espera a autorizacao no celular. Devolve a sessao, ou None se cancelado."""
    limite = time.time() + VALIDADE_QR
    while time.time() < limite:
        if cancelado.wait(2):
            return None
        try:
            ok, info = controle.login_result(token, CLIENTE, codigo)
        except OSError:         # falha momentanea de rede (requests herda de OSError)
            continue
        if ok:
            return info
    raise RuntimeError("O QR Code venceu. Gere outro e leia em até 3 minutos.")


def baixar_chaves(sessao, codigo):
    """Lista os aparelhos da conta, com a chave local de cada um."""
    api = CustomerApi(CustomerTokenInfo(sessao), CLIENTE, codigo, sessao["endpoint"], None)
    achados = {}
    casas = (api.get("/v1.0/m/life/users/homes") or {}).get("result") or []
    for casa in casas:
        r = api.get("/v1.0/m/life/ha/home/devices", {"homeId": str(casa["ownerId"])}) or {}
        for d in r.get("result") or []:
            if d.get("local_key"):
                achados[d["id"]] = {"id": d["id"], "name": (d.get("name") or "").strip(),
                                    "key": d["local_key"], "category": d.get("category", "")}
    if not achados:
        raise RuntimeError("Login feito, mas não há aparelhos nessa conta. "
                           "Confira se os interruptores aparecem no app que leu o QR Code.")
    return list(achados.values())


def motivo_tuya(r):
    return f"{r.get('msg') or 'sem detalhes'} (código {r.get('code', '?')})"


class Interruptor:
    def __init__(self, dados):
        self.dados = dados
        self.ligado = None      # True / False / None = sem contato
        self.aviso = "Aguardando..."
        self.ocupado = False
        # estes modulos aceitam poucas conexoes: um comando por vez em cada um
        self.trava = threading.Lock()

    def _conexao(self):
        d = self.dados
        return tinytuya.OutletDevice(
            d["id"], d["ip"], d["chave"], version=float(d.get("versao") or 3.3),
            connection_timeout=3, connection_retry_limit=1, connection_retry_delay=0)

    def _pronto(self):
        if not self.dados.get("chave"):
            self.ligado, self.aviso = None, "Falta a chave local"
            return False
        if not self.dados.get("ip"):
            self.ligado, self.aviso = None, "Não encontrado na rede"
            return False
        return True

    def _ler(self):
        r = self._conexao().status() or {}
        dps = r.get("dps")
        if not dps:
            self.ligado = None
            cod = str(r.get("Err", ""))
            self.aviso = "Chave local incorreta ou versão errada" if cod == "914" else "Sem resposta (ou chave incorreta)"
            return
        dp = str(self.dados.get("dp") or 1)
        if isinstance(dps.get(dp), bool):
            self.ligado, self.aviso = dps[dp], ""
        else:
            self.ligado = None
            opcoes = ", ".join(k for k, v in dps.items() if isinstance(v, bool)) or "nenhum"
            self.aviso = f"Canal {dp} não existe (disponíveis: {opcoes})"

    def ler(self):
        with self.trava:
            if self._pronto():
                try:
                    self._ler()
                except Exception as e:
                    self.ligado, self.aviso = None, f"Erro: {e}"

    def mudar(self, ligar):
        with self.trava:
            if not self._pronto():
                return
            try:
                r = self._conexao().set_status(ligar, int(self.dados.get("dp") or 1))
                if isinstance(r, dict) and r.get("Error"):
                    self.ligado = None
                    self.aviso = "Comando não chegou"
                    return
                self._ler()     # mostra o estado real, nao o desejado
            except Exception as e:
                self.ligado, self.aviso = None, f"Erro: {e}"


# ------------------------------------------------------------------------ tela
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Nova Switch Local")
        self.geometry("700x520")
        self.minsize(660, 340)
        self.configure(bg=COR["fundo"])
        self.fila = queue.Queue()
        self.exec = ThreadPoolExecutor(max_workers=12)
        self.buscando = False
        self.itens = []
        self.cards = {}
        self._montar()
        self.arquivo = ler_local()
        self.codigo = ""
        self.extras = {}        # campos do JSON que o programa nao conhece
        self.geracao = 0        # muda quando troca de arquivo
        if not self._abrir_dados():
            self.destroy()
            sys.exit(0)
        self.redesenhar()
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self.after(50, self._processar_fila)
        self.after(200, self._ciclo)
        self.after(400, self._inicio)

    # --- arquivo de dados
    def _usar(self, dados):
        self.extras = dict(dados)
        self.codigo = self.extras.pop("codigo_usuario")
        self.itens = [Interruptor(d) for d in self.extras.pop("interruptores")]

    def _abrir_dados(self):
        """Carrega o JSON ao iniciar. Nunca cria um vazio por cima de um problema."""
        while True:
            if self.arquivo == ARQUIVO and not os.path.exists(ARQUIVO):
                return True     # primeira vez
            try:
                self._usar(carregar(self.arquivo))
                return True
            except (OSError, ValueError) as e:
                r = messagebox.askyesnocancel(
                    "Nova Switch Local", f"Não consegui ler o arquivo de dados:\n{self.arquivo}\n\n{e}\n\n"
                    "Sim: tentar de novo (por exemplo, depois de ligar o servidor)\n"
                    "Não: escolher outro arquivo\nCancelar: fechar o programa")
            if r is None:
                return False
            if r is False:
                novo = filedialog.askopenfilename(title="Escolha o arquivo de dados",
                                                  filetypes=[("JSON", "*.json")])
                if novo:
                    try:
                        carregar(novo)
                        gravar_local(os.path.normpath(novo))
                        self.arquivo = os.path.normpath(novo)
                    except (OSError, ValueError) as e:
                        messagebox.showerror("Nova Switch Local", f"Não deu para usar esse arquivo:\n{e}")

    def trocar_arquivo(self, novo, pai):
        """Passa a usar outro JSON: carrega se ja existe, ou grava nele os dados atuais."""
        novo = os.path.normpath(os.path.abspath(novo))
        if os.path.normcase(novo) == os.path.normcase(self.arquivo):
            return False
        try:
            if os.path.exists(novo):
                dados = carregar(novo)
                if not messagebox.askyesno(
                        "Nova Switch Local", f"Esse arquivo já existe e tem {len(dados['interruptores'])} "
                        "interruptor(es).\n\nUsar os dados dele no lugar dos atuais?", parent=pai):
                    return False
            else:
                dados = self.dados()
                salvar(novo, dados)
            gravar_local(novo)
        except (OSError, ValueError) as e:
            messagebox.showerror("Nova Switch Local", f"Não deu para usar esse arquivo:\n{e}", parent=pai)
            return False
        self.arquivo = novo
        self.geracao += 1
        self._usar(json.loads(json.dumps(dados)))
        self.redesenhar()
        self._inicio()
        return True

    def dados(self):
        return {"codigo_usuario": self.codigo, **self.extras,
                "interruptores": [i.dados for i in self.itens]}

    def entrar(self, codigo):
        if codigo != self.codigo:
            self.codigo = codigo
            self.gravar()

    def deslogar(self):
        self.codigo = ""
        self.gravar()

    # --- infraestrutura
    def em_segundo_plano(self, func, ao_terminar):
        def roda():
            try:
                res, erro = func(), None
            except Exception as e:
                res, erro = None, e
            self.fila.put((ao_terminar, res, erro))
        self.exec.submit(roda)

    def _processar_fila(self):
        while True:
            try:
                cb, res, erro = self.fila.get_nowait()
            except queue.Empty:
                break
            try:
                cb(res, erro)
            except tk.TclError:
                pass            # janela ja fechada
        self.after(50, self._processar_fila)

    def _ciclo(self):
        for it in self.itens:
            self._executar(it, it.ler)
        self.after(INTERVALO_MS, self._ciclo)

    def _executar(self, it, acao):
        if it.ocupado:
            return
        it.ocupado = True

        def fim(_res, _erro):
            it.ocupado = False
            self.atualizar_card(it)
        self.em_segundo_plano(acao, fim)

    def gravar(self):
        try:
            salvar(self.arquivo, self.dados())
        except OSError as e:
            messagebox.showerror("Nova Switch Local", f"Não consegui salvar em:\n{self.arquivo}\n\n{e}",
                                 parent=self)

    def fechar(self):
        self.exec.shutdown(wait=False, cancel_futures=True)
        self.destroy()

    # --- montagem
    def botao(self, pai, texto, cmd, cor=None, **kw):
        cor = cor or COR["botao"]
        return tk.Button(pai, text=texto, command=cmd, bg=cor, fg=COR["texto"], relief="flat",
                         activebackground=cor, activeforeground="white", bd=0, padx=12, pady=6,
                         font=(FONTE, 10), cursor="hand2", **kw)

    def _montar(self):
        topo = tk.Frame(self, bg=COR["fundo"])
        topo.pack(fill="x", padx=14, pady=(14, 8))
        self.bt_buscar = self.botao(topo, "Procurar na rede", self.buscar)
        self.bt_buscar.pack(side="left")
        self.botao(topo, "Obter chaves", lambda: JanelaChaves(self)).pack(side="left", padx=6)
        self.botao(topo, "Configurações", lambda: JanelaConfig(self)).pack(side="left")
        self.botao(topo, "Desligar todos", lambda: self.todos(False)).pack(side="right")
        self.botao(topo, "Ligar todos", lambda: self.todos(True)).pack(side="right", padx=6)

        self.rodape = tk.Label(self, text="", bg=COR["fundo"], fg=COR["fraco"],
                               font=(FONTE, 9), anchor="w", justify="left", wraplength=660)
        self.rodape.pack(side="bottom", fill="x", padx=14, pady=8)

        meio = tk.Frame(self, bg=COR["fundo"])
        meio.pack(fill="both", expand=True, padx=(14, 4))
        self.canvas = tk.Canvas(meio, bg=COR["fundo"], highlightthickness=0)
        barra = ttk.Scrollbar(meio, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.lista = tk.Frame(self.canvas, bg=COR["fundo"])
        jan = self.canvas.create_window(0, 0, window=self.lista, anchor="nw")
        self.lista.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(jan, width=e.width))
        self.canvas.bind("<MouseWheel>", self._rolar)
        self.lista.bind("<MouseWheel>", self._rolar)

    def _rolar(self, e):
        if self.lista.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def redesenhar(self):
        for w in self.lista.winfo_children():
            w.destroy()
        self.cards = {}
        if not self.itens:
            tk.Label(self.lista, bg=COR["fundo"], fg=COR["fraco"], font=(FONTE, 11), justify="left",
                     text="Nenhum interruptor ainda.\nAguarde a busca na rede ou clique em "
                          "\"Obter chaves\".").pack(anchor="w", pady=30)
        for it in self.itens:
            self._card(it)

    def _card(self, it):
        c = tk.Frame(self.lista, bg=COR["card"])
        c.pack(fill="x", pady=4, padx=(0, 8))
        bt = tk.Button(c, width=11, relief="flat", bd=0, fg="white", activeforeground="white",
                       font=(FONTE, 11, "bold"), pady=8, cursor="hand2",
                       command=lambda: self.alternar(it))
        bt.pack(side="right", padx=12, pady=12)
        self.botao(c, "Editar", lambda: JanelaEditar(self, it), cor=COR["card"]).pack(side="right")
        esq = tk.Frame(c, bg=COR["card"])
        esq.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        nome = tk.Label(esq, bg=COR["card"], fg=COR["texto"], font=(FONTE, 12, "bold"), anchor="w")
        nome.pack(fill="x")
        info = tk.Label(esq, bg=COR["card"], fg=COR["fraco"], font=(FONTE, 9), anchor="w")
        info.pack(fill="x")
        for w in (c, esq, nome, info):
            w.bind("<MouseWheel>", self._rolar)
        self.cards[id(it)] = (nome, info, bt)
        self.atualizar_card(it)

    def atualizar_card(self, it):
        if id(it) not in self.cards:
            return
        nome, info, bt = self.cards[id(it)]
        nome.config(text=it.dados.get("nome") or it.dados["id"])
        ip = it.dados.get("ip") or "sem IP"
        info.config(text=f"{ip}  ·  {it.aviso}" if it.aviso else ip,
                    fg=COR["erro"] if it.ligado is None and it.aviso != "Aguardando..." else COR["fraco"])
        if it.ligado is None:
            bt.config(text="---", bg=COR["botao"], activebackground=COR["botao"], state="disabled")
        else:
            cor = COR["on"] if it.ligado else COR["off"]
            bt.config(text="LIGADO" if it.ligado else "DESLIGADO", bg=cor,
                      activebackground=cor, state="normal")

    # --- acoes
    def alternar(self, it):
        if it.ligado is not None:
            self._comandar(it, not it.ligado)

    def _comandar(self, it, ligar):
        # se houver leitura em andamento, a trava do aparelho enfileira o comando
        self.cards[id(it)][2].config(text="...", state="disabled")
        it.ocupado = True

        def fim(_r, _e):
            it.ocupado = False
            self.atualizar_card(it)
        self.em_segundo_plano(lambda: it.mudar(ligar), fim)

    def todos(self, ligar):
        alvos = [i for i in self.itens if i.ligado is not None and i.ligado != ligar]
        if not alvos:
            self.rodape.config(text="Nada a mudar.")
            return
        verbo = "Ligar" if ligar else "Desligar"
        nomes = "\n".join("• " + (i.dados.get("nome") or i.dados["id"]) for i in alvos)
        if messagebox.askyesno("Nova Switch Local", f"{verbo} estes interruptores?\n\n{nomes}", parent=self):
            for i in alvos:
                self._comandar(i, ligar)

    def _inicio(self):
        """So varre a rede se precisar: normalmente o IP salvo ainda vale."""
        if not self.itens or any(not i.dados.get("ip") for i in self.itens):
            self.buscar()
        else:
            self.rodape.config(text="Conectando...")
            for it in self.itens:
                self._executar(it, it.ler)
            self.after(6000, self._conferir_inicio)

    def _conferir_inicio(self):
        if any(i.ligado is None for i in self.itens):
            self.buscar()       # algum IP deve ter mudado
        elif not self.buscando:
            self.rodape.config(text=f"{len(self.itens)} interruptor(es) conectado(s).")

    def _achou(self, res, _erro):
        """Mostra cada interruptor assim que e encontrado, sem esperar o fim da busca."""
        dev_id, d = res
        for it in self.itens:
            if it.dados["id"] == dev_id:
                it.dados.update(d)
                self._executar(it, it.ler)

    def buscar(self):
        if self.buscando:
            return
        self.buscando = True
        self.bt_buscar.config(state="disabled")
        self.rodape.config(text="Procurando aparelhos na rede...")
        dados = [dict(i.dados) for i in self.itens]
        geracao = self.geracao

        def fim(res, erro):
            if geracao == self.geracao:
                self._fim_busca(res, erro)
            else:               # trocou de arquivo no meio: refaz com os dados novos
                self.buscando = False
                self.bt_buscar.config(state="normal")
                self._inicio()
        self.em_segundo_plano(lambda: procurar_na_rede(
            dados, lambda i, d: self.fila.put((self._achou, (i, d), None))), fim)

    def _fim_busca(self, res, erro):
        self.buscando = False
        self.bt_buscar.config(state="normal")
        if erro:
            self.rodape.config(text=f"Falha na busca: {erro}")
            return
        achados, redes, sobras = res
        conhecidos = {i.dados["id"]: i for i in self.itens}
        novos = 0
        for dev_id, d in achados.items():
            if dev_id in conhecidos:
                conhecidos[dev_id].dados.update(d)      # IP pode mudar com o DHCP
            else:
                self.itens.append(Interruptor(
                    {"nome": f"Aparelho Tuya {d['ip']}", "id": dev_id, "chave": "", "dp": 1,
                     "sem_nome": True, **d}))
                novos += 1
        if achados:
            self.gravar()
            self.redesenhar()
        if achados:
            msg = f"{len(achados)} interruptor(es) encontrado(s)."
        elif sobras and not self.itens:
            msg = f"Há {len(sobras)} aparelho(s) Tuya na rede. Clique em \"Obter chaves\"."
        elif sobras:
            msg = "Nenhum dos seus interruptores respondeu."
        else:
            msg = f"Nenhum aparelho Tuya encontrado em: {', '.join(r + '.x' for r in redes) or 'nenhuma rede local'}."
        if sobras and self.itens:
            msg += f" Outros aparelhos Tuya, sem chave: {', '.join(sobras)}."
        if any(not i.dados.get("chave") for i in self.itens):
            msg += " Clique em \"Obter chaves\" para poder controlar."
        self.rodape.config(text=msg)

    def importar(self, escolhidos):
        conhecidos = {i.dados["id"]: i for i in self.itens}
        for d in escolhidos:
            it = conhecidos.get(d["id"])
            if it is None:
                it = Interruptor({"nome": d["name"], "id": d["id"], "ip": "", "versao": "3.3", "dp": 1})
                self.itens.append(it)
            elif it.dados.pop("sem_nome", False):
                it.dados["nome"] = d["name"] or it.dados["nome"]
            it.dados["chave"] = d["key"]
        self.gravar()
        self.redesenhar()
        self.buscar()


class Janela(tk.Toplevel):
    def __init__(self, app, titulo):
        super().__init__(app, bg=COR["fundo"], padx=18, pady=16)
        self.app = app
        self.title(titulo)
        self.transient(app)
        self.resizable(False, False)

    def rotulo(self, texto, linha, cor="texto", **kw):
        w = tk.Label(self, text=texto, bg=COR["fundo"], fg=COR[cor], font=(FONTE, 10),
                     justify="left", anchor="w")
        w.grid(row=linha, column=0, sticky="w", pady=4, padx=(0, 10), **kw)
        return w

    def campo(self, texto, linha, valor="", **kw):
        self.rotulo(texto, linha)
        e = tk.Entry(self, width=40, bg=COR["card"], fg=COR["texto"], relief="flat",
                     insertbackground="white", font=(FONTE, 10), **kw)
        e.insert(0, valor)
        e.grid(row=linha, column=1, sticky="we", pady=4, ipady=4)
        return e


class JanelaChaves(Janela):
    def __init__(self, app):
        super().__init__(app, "Obter chaves locais")
        self.rotulo("No celular, no app Tuya Smart ou Smart Life:\n"
                    "Eu  >  engrenagem  >  Conta e segurança  >  Código de usuário (User Code)",
                    0, "fraco", columnspan=2)
        self.cod = self.campo("Código de usuário", 1, app.codigo)
        self.msg = self.rotulo("", 2, "erro", columnspan=2)
        self.msg.config(wraplength=440)
        self.quadro = tk.Frame(self, bg=COR["fundo"])
        self.quadro.grid(row=3, column=0, columnspan=2)
        self.bt = app.botao(self, "Gerar QR Code", self.ir, cor=COR["on"])
        self.bt.grid(row=4, column=1, sticky="e", pady=(8, 0))
        self.cancelado = threading.Event()
        self.bind("<Destroy>", lambda e: e.widget is self and self.cancelado.set())
        self.bind("<Return>", lambda e: self.bt.invoke())
        self.cod.focus_set()
        if app.codigo:
            self.ir()           # ja logado: vai direto para o QR Code

    def ir(self):
        self.codigo = self.cod.get().strip()
        if not self.codigo:
            self.msg.config(text="Preencha o código de usuário.")
            return
        self.bt.config(state="disabled")
        self.msg.config(text="Pedindo o QR Code à Tuya...")
        self.app.em_segundo_plano(lambda: pedir_qr(self.codigo), self.mostrar_qr)

    def limpar(self):
        for w in self.quadro.winfo_children():
            w.destroy()

    def falhou(self, erro):
        self.limpar()
        self.bt.config(state="normal")
        self.msg.config(text=str(erro))

    def mostrar_qr(self, res, erro):
        if self.cancelado.is_set():
            return
        if erro:
            self.falhou(erro)
            return
        controle, token = res
        self.app.entrar(self.codigo)    # a Tuya aceitou o codigo: fica guardado
        self.limpar()
        qr = qrcode.QRCode(border=4)
        qr.add_data(f"tuyaSmart--qrLogin?token={token}")
        qr.make(fit=True)
        m, lado = qr.get_matrix(), 7
        c = tk.Canvas(self.quadro, width=len(m) * lado, height=len(m) * lado, bg="white",
                      highlightthickness=0)
        for y, linha in enumerate(m):
            for x, preto in enumerate(linha):
                if preto:
                    c.create_rectangle(x * lado, y * lado, (x + 1) * lado, (y + 1) * lado,
                                       fill="black", width=0)
        c.pack(pady=6)
        self.msg.config(text="Leia com o app (Eu > ícone de leitura no canto superior) e confirme "
                             "no celular. O resto é automático.")

        def aguardar():
            sessao = esperar_leitura(controle, token, self.codigo, self.cancelado)
            return baixar_chaves(sessao, self.codigo) if sessao else None
        self.app.em_segundo_plano(aguardar, self.chegou)

    def chegou(self, lista, erro):
        if self.cancelado.is_set():
            return
        if erro:
            self.falhou(erro)
            return
        if all(d["category"] in CATEGORIAS for d in lista):
            self.destroy()
            self.app.importar(lista)
            return
        self.limpar()
        self.msg.config(text="Marque os que são interruptores:")
        conhecidos = {i.dados["id"] for i in self.app.itens}
        self.marcas = []
        for n, d in enumerate(sorted(lista, key=lambda x: x["name"].lower())):
            v = tk.BooleanVar(self, d["category"] in CATEGORIAS)
            extra = "  (na rede)" if d["id"] in conhecidos else ""
            tk.Checkbutton(self.quadro, text=(d["name"] or d["id"]) + extra, variable=v, bg=COR["fundo"],
                           fg=COR["texto"], selectcolor=COR["card"], activebackground=COR["fundo"],
                           activeforeground="white", font=(FONTE, 10), anchor="w"
                           ).grid(row=n // 2, column=n % 2, sticky="w", padx=(0, 16))
            self.marcas.append((v, d))
        self.bt.config(text="Adicionar marcados", command=self.confirmar, state="normal")

    def confirmar(self):
        escolhidos = [d for v, d in self.marcas if v.get()]
        self.destroy()
        self.app.importar(escolhidos)


class JanelaConfig(Janela):
    def __init__(self, app):
        super().__init__(app, "Configurações")
        self.rotulo("Arquivo de dados", 0)
        self.local = self.rotulo("", 1, "fraco", columnspan=2)
        self.local.config(wraplength=480)
        app.botao(self, "Escolher outro local...", self.escolher).grid(row=2, column=0, sticky="w", pady=(2, 16))
        self.rotulo("Código de usuário (Tuya Smart / Smart Life)", 3)
        self.conta = self.rotulo("", 4, "fraco")
        self.bt = app.botao(self, "", self.conta_clique)
        self.bt.grid(row=5, column=0, sticky="w", pady=(2, 0))
        app.botao(self, "Fechar", self.destroy, cor=COR["on"]).grid(row=6, column=1, sticky="e", pady=(16, 0))
        self.atualizar()

    def atualizar(self):
        self.local.config(text=self.app.arquivo)
        self.conta.config(text=self.app.codigo or "Nenhum código guardado")
        self.bt.config(text="Deslogar" if self.app.codigo else "Entrar")

    def escolher(self):
        novo = filedialog.asksaveasfilename(
            parent=self, title="Onde guardar os dados (ou escolha um arquivo que já existe)",
            initialdir=os.path.dirname(self.app.arquivo), initialfile="interruptores.json",
            defaultextension=".json", filetypes=[("JSON", "*.json")], confirmoverwrite=False)
        if novo:
            self.app.trocar_arquivo(novo, self)
            self.atualizar()

    def conta_clique(self):
        if not self.app.codigo:
            app = self.app
            self.destroy()
            JanelaChaves(app)
        elif messagebox.askyesno("Nova Switch Local", "Apagar o código de usuário guardado?\n\n"
                                 "Os interruptores continuam na lista e funcionando.", parent=self):
            self.app.deslogar()
            self.atualizar()


class JanelaEditar(Janela):
    def __init__(self, app, it):
        super().__init__(app, "Editar interruptor")
        self.it = it
        d = it.dados
        self.nome = self.campo("Nome", 0, d.get("nome", ""))
        self.ip = self.campo("IP", 1, d.get("ip", ""))
        self.chave = self.campo("Chave local", 2, d.get("chave", ""), show="•")
        self.versao = self.campo("Versão (3.1 a 3.5)", 3, d.get("versao", "3.3"))
        self.dp = self.campo("Canal (normalmente 1)", 4, str(d.get("dp", 1)))
        self.rotulo(f"ID: {d['id']}", 5, "fraco", columnspan=2)
        app.botao(self, "Remover", self.remover, cor=COR["fundo"]).grid(row=6, column=0, sticky="w", pady=(8, 0))
        app.botao(self, "Salvar", self.salvar, cor=COR["on"]).grid(row=6, column=1, sticky="e", pady=(8, 0))

    def salvar(self):
        versao, dp = self.versao.get().strip(), self.dp.get().strip()
        if versao not in ("3.1", "3.2", "3.3", "3.4", "3.5") or not dp.isdigit():
            messagebox.showwarning("Nova Switch Local", "Versão ou canal inválido.", parent=self)
            return
        d = self.it.dados
        if self.nome.get().strip() != d.get("nome"):
            d.pop("sem_nome", None)
        d.update(nome=self.nome.get().strip(), ip=self.ip.get().strip(), chave=self.chave.get().strip(),
                 versao=versao, dp=int(dp))
        self.app.gravar()
        self.app.atualizar_card(self.it)
        self.app._executar(self.it, self.it.ler)
        self.destroy()

    def remover(self):
        if messagebox.askyesno("Nova Switch Local", "Remover da lista deste programa?\n"
                               "O aparelho continua normal no app do celular.", parent=self):
            self.app.itens.remove(self.it)
            self.app.gravar()
            self.app.redesenhar()
            self.destroy()


if __name__ == "__main__":
    App().mainloop()
