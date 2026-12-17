@echo off
setlocal
py -m venv .venv
call .venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
