<h1 align="center">💡 Tuya Nova Switch</h1>

<p align="center">
  Tuya Nova Switch is a Windows app that turns Tuya-based Wi-Fi switches, such as the NovaDigital Mini 1CH, on and off directly over the local network. Commands go straight from the PC to the switch, and the internet is only needed to fetch the local key of each device.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Status-Active-success">
  <img src="https://img.shields.io/badge/Platform-Windows-blue">
  <img src="https://img.shields.io/badge/Language-Python-orange">
  <img src="https://img.shields.io/badge/Interface-Tkinter-lightgrey">
  <img src="https://img.shields.io/badge/Integration-Tuya-FF4800">
  <img src="https://img.shields.io/badge/App%20Language-PT--BR-purple">
</p>

---

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

#### 🏠 LOCAL CONTROL

<ul>
<li>Turns each switch on or off over the LAN</li>
<li>Shows the real state, refreshed every 5 seconds</li>
<li>Turns all switches on or off at once, after confirmation</li>
<li>Keeps working without internet once the keys are saved</li>
</ul><br>

</td>
<td width="50%" valign="top">

#### 🔑 QR CODE LOGIN

<ul>
<li>Gets the local keys through the Tuya Smart or Smart Life app</li>
<li>No Tuya developer account required</li>
<li>Remembers the user code until you log out</li>
</ul><br>

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### 🔎 NETWORK DISCOVERY

<ul>
<li>Scans the local network for Tuya devices</li>
<li>Identifies each switch by its own key</li>
<li>Connects right away using the last known IP</li>
<li>Searches again when the router changes an IP</li>
</ul><br>

</td>
<td width="50%" valign="top">

#### 📁 DATA FILE

<ul>
<li>Stores the user code, switches and keys in a single JSON file</li>
<li>The location can be changed, including to a network folder</li>
<li>Never overwrites a file it could not read</li>
</ul><br>

</td>
</tr>
</table>

---

## 📸 Pictures

<p align="center">
<img width="600" alt="Main window" src="docs/images/main-window.png" />
<br>
<img width="380" alt="QR Code login" src="docs/images/get-keys.png" />
<img width="350" alt="Settings" src="docs/images/settings.png" />
</p>

---

## 🚀 How to Run

### 1️⃣ Install and open

Install [Python 3](https://www.python.org/downloads/), download this repository and run `Nova_Switch.bat`. The libraries are installed on the first run.

It can also be started from the terminal:

```bash
pip install -r requirements.txt
python nova_switch.py
```

### 2️⃣ Get the keys

1. In the Tuya Smart or Smart Life app, open **Me > Settings > Account and Security > User Code**.
2. In the program, click **Obter chaves** (Get keys) and enter the code.
3. Scan the QR Code with the phone app and confirm.

> [!NOTE]
> The switches must be paired with **Tuya Smart** or **Smart Life**. The NovaDigital app cannot authorize this login, so a switch paired there must be removed and paired again.

### 3️⃣ Control the switches

Click the button next to each switch to turn it on (**LIGADO**) or off (**DESLIGADO**).

---

## ⚙️ Configuration

| File | Description |
|---|---|
| `interruptores.json` | User code, switches and local keys. Created automatically, following `interruptores.example.json` |
| `nova_switch.cfg` | Location of the data file, when changed in **Configurações** (Settings) |

> [!WARNING]
> `interruptores.json` contains the keys that control your devices. It is already in `.gitignore` and should never be published.

---

## 🛠️ Technologies

<ul>
  <li>Python</li>
  <li>Tkinter</li>
  <li>TinyTuya</li>
  <li>Tuya Device Sharing SDK</li>
  <li>QR Code</li>
  <li>JSON</li>
</ul>

---

## ⚠️ Notes

- The PC and the switches must be on the same network. Guest networks and VPNs can prevent the discovery.
- Close the phone app if a switch does not respond, because it accepts only a few connections at a time.
- The local key changes whenever a switch is paired again. When that happens, get the keys again.
- Tested with the NovaDigital Mini 1CH. Other single-channel Tuya switches may work, but were not tested.
- The login uses the public ID that Tuya provides for Home Assistant, so this name may appear on the phone.
- Independent project, not affiliated with Tuya or NovaDigital.

---

<p align="center">
  Built to keep your switches under local control. 💡
</p>
