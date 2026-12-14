@echo off
cd /d "%~dp0"
py -3 -m unittest test_v09.py test_acceptance_20.py -v
