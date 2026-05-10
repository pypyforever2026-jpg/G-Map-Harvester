# 🛰️ GeoSatellite Harvester (G-Map-Harvester)

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-blue?style=for-the-badge&logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Library-AsyncIO-orange?style=for-the-badge" alt="AsyncIO">
  <img src="https://img.shields.io/badge/Security-AES--256-red?style=for-the-badge" alt="AES-256">
  <img src="https://img.shields.io/badge/Integration-Telegram-blue?style=for-the-badge&logo=telegram" alt="Telegram">
</p>

**GeoSatellite Harvester** is a high-performance, asynchronous engine designed for large-scale retrieval of satellite imagery tiles. Built with stealth and scalability in mind, it automates the entire pipeline from coordinate conversion to encrypted cloud archiving.

---

## ⚡ Key Features

- **🚀 Blazing Fast:** Powered by `AsyncIO` and `aiohttp` for high-concurrency downloading.
- **🛡️ Proxy Orchestration:** Built-in integration with **V2Ray/Xray Core** for automatic IP rotation and rate-limit bypassing.
- **🔐 Secure Archiving:** Automatic **AES-256 encrypted ZIP** bundling via `pyzipper` for maximum data privacy.
- **🤖 Telegram Pipeline:** Real-time progress updates and automatic archive uploads to Telegram.
- **🌍 GIS Intelligence:** Seamlessly translates global Lat/Lon bounding boxes into XYZ tile schemas.
- **🔄 Smart Resume:** Intelligent logging system to skip already processed tiles after restarts.

---

## 🛠️ Quick Start

1. **Clone & Install:**
   ```bash
   git clone [https://github.com/pypyforever2026-jpg/G-Map-Harvester.git](https://github.com/pypyforever2026-jpg/G-Map-Harvester.git)
   cd G-Map-Harvester
   pip install aiohttp requests pyzipper aiohttp_socks async_timeout|

Configure:
Update TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, and ZIP_PASSWORD in main.py.


Run:

Bash
python main.py

📊 Technical ArchitectureComponentTechnologyNetworkingaiohttp (Async)Proxy ManagementV2Ray Core APIEncryptionAES-256Cloud DeliveryTelegram Bot API
