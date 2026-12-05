#!/bin/sh
# Lance Baobab Académie. Usage : ./lancer.sh   (puis ouvrir http://localhost:8000)
cd "$(dirname "$0")" && exec python3 server.py
