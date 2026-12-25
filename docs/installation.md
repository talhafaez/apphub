# Installation & Development Setup

## System Dependencies (Debian / Ubuntu / Linux Mint / Kali)

```bash
sudo apt update
sudo apt install -y python3 python3-pyqt6 python3-psutil python3-gi python3-pytest policykit-1 dpkg-dev
```

## Running from Source

```bash
python3 main.py
```

## Building the `.deb` Package

```bash
./packaging/build_deb.sh
sudo apt install ./dist/apphub_1.0.0_all.deb
```

## Removing the `.deb` Package

```bash
sudo apt remove apphub
# Or to also remove any package config:
sudo apt purge apphub
```
