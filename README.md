<h1 align="center">💡 Tuya Nova Switch</h1>

<p align="center">
  O Tuya Nova Switch é um aplicativo para Windows que liga e desliga interruptores Wi-Fi baseados em Tuya, como o NovaDigital Mini 1CH, diretamente pela rede local. Os comandos vão direto do PC para o interruptor, e a internet só é necessária para obter a chave local de cada aparelho.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Status-Ativo-success">
  <img src="https://img.shields.io/badge/Plataforma-Windows-blue">
  <img src="https://img.shields.io/badge/Linguagem-Python-orange">
  <img src="https://img.shields.io/badge/Interface-Tkinter-lightgrey">
  <img src="https://img.shields.io/badge/Integra%C3%A7%C3%A3o-Tuya-FF4800">
  <img src="https://img.shields.io/badge/Idioma%20do%20App-PT--BR-purple">
</p>

---

## ✨ Funcionalidades

<table>
<tr>
<td width="50%" valign="top">

#### 🏠 CONTROLE LOCAL

<ul>
<li>Liga ou desliga cada interruptor pela rede local</li>
<li>Mostra o estado real, atualizado a cada 5 segundos</li>
<li>Liga ou desliga todos os interruptores de uma vez, após confirmação</li>
<li>Continua funcionando sem internet depois que as chaves são salvas</li>
</ul><br>

</td>
<td width="50%" valign="top">

#### 🔑 LOGIN POR QR CODE

<ul>
<li>Obtém as chaves locais pelo app Tuya Smart ou Smart Life</li>
<li>Não exige conta de desenvolvedor da Tuya</li>
<li>Guarda o código de usuário até você deslogar</li>
</ul><br>

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### 🔎 BUSCA NA REDE

<ul>
<li>Procura aparelhos Tuya na rede local</li>
<li>Identifica cada interruptor pela própria chave</li>
<li>Conecta na hora usando o último IP conhecido</li>
<li>Procura de novo quando o roteador muda um IP</li>
</ul><br>

</td>
<td width="50%" valign="top">

#### 📁 ARQUIVO DE DADOS

<ul>
<li>Guarda o código de usuário, os interruptores e as chaves em um único arquivo JSON</li>
<li>O local pode ser alterado, inclusive para uma pasta de rede</li>
<li>Nunca sobrescreve um arquivo que não conseguiu ler</li>
</ul><br>

</td>
</tr>
</table>

---

## 📸 Imagens

<p align="center">
<img width="600" alt="Janela principal" src="docs/images/main-window.png" />
<br>
<img width="380" alt="Login por QR Code" src="docs/images/get-keys.png" />
<img width="350" alt="Configurações" src="docs/images/settings.png" />
</p>

---

## 🚀 Como Executar

### 1️⃣ Instalar e abrir

Instale o [Python 3](https://www.python.org/downloads/), baixe este repositório e execute o `Nova_Switch.bat`. As bibliotecas são instaladas na primeira execução.

Também é possível iniciar pelo terminal:

```bash
pip install -r requirements.txt
python nova_switch.py
```

### 2️⃣ Obter as chaves

1. No app Tuya Smart ou Smart Life, abra **Eu > engrenagem > Conta e segurança > Código de usuário (User Code)**.
2. No programa, clique em **Obter chaves** e informe o código.
3. Leia o QR Code com o app do celular e confirme.

> [!NOTE]
> Os interruptores precisam estar pareados com o **Tuya Smart** ou o **Smart Life**. O app NovaDigital não consegue autorizar esse login, então um interruptor pareado nele precisa ser removido e pareado novamente.

### 3️⃣ Controlar os interruptores

Clique no botão ao lado de cada interruptor para ligá-lo (**LIGADO**) ou desligá-lo (**DESLIGADO**).

---

## ⚙️ Configuração

| Arquivo | Descrição |
|---|---|
| `interruptores.json` | Código de usuário, interruptores e chaves locais. Criado automaticamente, no formato de `interruptores.example.json` |
| `nova_switch.cfg` | Local do arquivo de dados, quando alterado em **Configurações** |

> [!WARNING]
> O `interruptores.json` contém as chaves que controlam seus aparelhos. Ele já está no `.gitignore` e nunca deve ser publicado.

---

## 🛠️ Tecnologias

<ul>
  <li>Python</li>
  <li>Tkinter</li>
  <li>TinyTuya</li>
  <li>Tuya Device Sharing SDK</li>
  <li>QR Code</li>
  <li>JSON</li>
</ul>

---

## ⚠️ Observações

- O PC e os interruptores precisam estar na mesma rede. Redes de convidados e VPNs podem impedir a busca.
- Feche o app do celular se um interruptor não responder, pois ele aceita poucas conexões ao mesmo tempo.
- A chave local muda sempre que um interruptor é pareado de novo. Quando isso acontecer, obtenha as chaves novamente.
- Testado com o NovaDigital Mini 1CH. Outros interruptores Tuya de um canal podem funcionar, mas não foram testados.
- O login usa o ID público que a Tuya fornece para o Home Assistant, então esse nome pode aparecer no celular.
- Projeto independente, sem vínculo com a Tuya ou a NovaDigital.

---

<p align="center">
  Feito para manter seus interruptores sob controle local. 💡
</p>
